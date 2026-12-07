// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api.dart';
import '../session.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int tab = 0;
  List<Map<String, dynamic>> properties = [];
  List<Map<String, dynamic>> companies = [];
  List<Map<String, dynamic>> requests = [];
  String? companyId;
  String? error;
  final inviteToken = TextEditingController();

  @override
  void dispose() {
    inviteToken.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loadedProperties = await api.properties();
      final loadedCompanies = await api.companies();
      List<Map<String, dynamic>> loadedRequests = [];
      final selected = companyId ?? (loadedCompanies.isEmpty ? null : loadedCompanies.first['id'] as String);
      if (selected != null) loadedRequests = await api.companyRequests(selected);
      if (!mounted) return;
      setState(() {
        properties = loadedProperties;
        companies = loadedCompanies;
        companyId = selected;
        requests = loadedRequests;
        error = null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _acceptInvite() async {
    try {
      await ref.read(apiProvider).acceptInvite(inviteToken.text.trim());
      inviteToken.clear();
      await _load();
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(sessionProvider).me;
    final showJobs = companies.isNotEmpty;
    final showProperties = properties.isNotEmpty || !showJobs;
    final both = showJobs && properties.isNotEmpty;
    final openJobs = requests.where((row) => row['status'] != 'completed' && row['status'] != 'cancelled').toList();
    final finished = requests.where((row) => row['status'] == 'completed').toList();
    return Scaffold(
      appBar: AppBar(
        title: Text(me?['name'] as String? ?? 'Ara'),
        actions: [
          if (me?['is_support_admin'] == true)
            IconButton(onPressed: () => context.push('/admin'), icon: const Icon(Icons.admin_panel_settings), tooltip: 'Support admin'),
          IconButton(onPressed: () => ref.read(sessionProvider.notifier).signOut(), icon: const Icon(Icons.logout)),
        ],
      ),
      body: Column(
        children: [
          if (both)
            Padding(
              padding: const EdgeInsets.all(12),
              child: SegmentedButton<int>(
                segments: const [
                  ButtonSegment(value: 0, label: Text('Properties')),
                  ButtonSegment(value: 1, label: Text('Jobs')),
                ],
                selected: {tab},
                onSelectionChanged: (value) => setState(() => tab = value.first),
              ),
            ),
          if (error != null) Text(error!),
          Expanded(
            child: (both ? tab == 0 : showProperties) ? _properties() : _jobs(openJobs, finished),
          ),
        ],
      ),
      floatingActionButton: (both ? tab == 0 : showProperties)
          ? FloatingActionButton.extended(onPressed: _newProperty, icon: const Icon(Icons.add_home), label: const Text('Property'))
          : null,
    );
  }

  Widget _properties() {
    return ListView(
      children: [
        ListTile(
          title: const Text('Accept an invitation'),
          subtitle: TextField(controller: inviteToken, decoration: const InputDecoration(labelText: 'Invite token')),
          trailing: FilledButton(onPressed: _acceptInvite, child: const Text('Accept')),
        ),
        if (companies.isNotEmpty)
          ListTile(
            title: const Text('Onboarding draft'),
            subtitle: const Text('Create a draft house and send the owner one claim invite.'),
            trailing: FilledButton(onPressed: _draft, child: const Text('Draft')),
          ),
        for (final property in properties)
          ListTile(
            title: Text((property['name'] as String).isEmpty ? property['line1'] as String : property['name'] as String),
            subtitle: Text('${property['kind']} · ${property['line1']} · ${property['status']}'),
            onTap: () => context.push('/properties/${property['id']}'),
          ),
      ],
    );
  }

  Widget _jobs(List<Map<String, dynamic>> openJobs, List<Map<String, dynamic>> finished) {
    return ListView(
      children: [
        if (companies.length > 1)
          DropdownButton<String>(
            value: companyId,
            items: [
              for (final company in companies)
                DropdownMenuItem(value: company['id'] as String, child: Text(company['name'] as String)),
            ],
            onChanged: (value) {
              companyId = value;
              _load();
            },
          ),
        const ListTile(title: Text('Open')),
        for (final job in openJobs) _jobTile(job),
        const ListTile(title: Text('Finished')),
        for (final job in finished) _jobTile(job),
      ],
    );
  }

  Widget _jobTile(Map<String, dynamic> job) {
    return ListTile(
      title: Text(job['problem'] as String? ?? job['work_summary'] as String? ?? 'Job'),
      subtitle: Text('${job['status']} · ${job['address_snapshot']}'),
      onTap: () => context.push('/requests/${job['id']}'),
    );
  }

  Future<void> _newProperty() async {
    final created = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (context) => const _PropertyDialog(),
    );
    if (created == null) return;
    try {
      await ref.read(apiProvider).createProperty(created);
      await _load();
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _draft() async {
    if (companies.isEmpty) return;
    final created = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (context) => const _PropertyDialog(draft: true),
    );
    if (created == null || companyId == null && companies.isEmpty) return;
    final id = companyId ?? companies.first['id'] as String;
    try {
      final property = await ref.read(apiProvider).createDraft(id, created);
      if (mounted) context.push('/properties/${property['id']}');
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }
}

class _PropertyDialog extends StatefulWidget {
  const _PropertyDialog({this.draft = false});
  final bool draft;

  @override
  State<_PropertyDialog> createState() => _PropertyDialogState();
}

class _PropertyDialogState extends State<_PropertyDialog> {
  final line1 = TextEditingController();
  final city = TextEditingController(text: 'Austin');
  final region = TextEditingController(text: 'TX');
  final postal = TextEditingController();
  String kind = 'house';
  String role = 'owner';

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.draft ? 'Draft property' : 'New property'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          DropdownButton<String>(
            value: kind,
            items: const [
              DropdownMenuItem(value: 'house', child: Text('House')),
              DropdownMenuItem(value: 'complex', child: Text('Complex')),
              DropdownMenuItem(value: 'building', child: Text('Building')),
            ],
            onChanged: (value) => setState(() => kind = value ?? kind),
          ),
          TextField(controller: line1, decoration: const InputDecoration(labelText: 'Street')),
          TextField(controller: city, decoration: const InputDecoration(labelText: 'City')),
          TextField(controller: region, decoration: const InputDecoration(labelText: 'Region')),
          TextField(controller: postal, decoration: const InputDecoration(labelText: 'Postal code')),
          if (!widget.draft)
            DropdownButton<String>(
              value: role,
              items: const [
                DropdownMenuItem(value: 'owner', child: Text('I am the owner')),
                DropdownMenuItem(value: 'manager', child: Text('I am the manager')),
              ],
              onChanged: (value) => setState(() => role = value ?? role),
            ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(
          onPressed: () => Navigator.pop(context, {
            'kind': kind,
            'line1': line1.text,
            'city': city.text,
            'region': region.text,
            'postal_code': postal.text,
            'country': 'US',
            'as_role': role,
          }),
          child: const Text('Save'),
        ),
      ],
    );
  }
}
