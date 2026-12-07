// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api.dart';
import '../session.dart';

class PropertyScreen extends ConsumerStatefulWidget {
  const PropertyScreen({super.key, required this.propertyId});
  final String propertyId;

  @override
  ConsumerState<PropertyScreen> createState() => _PropertyScreenState();
}

class _PropertyScreenState extends ConsumerState<PropertyScreen> {
  List<Map<String, dynamic>> appliances = [];
  List<Map<String, dynamic>> hires = [];
  List<Map<String, dynamic>> companies = [];
  String? error;
  final phone = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  @override
  void dispose() {
    phone.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loadedAppliances = await api.appliances(widget.propertyId);
      final loadedHires = await api.hires(widget.propertyId);
      final loadedCompanies = await api.companies();
      if (!mounted) return;
      setState(() {
        appliances = loadedAppliances;
        hires = loadedHires;
        companies = loadedCompanies;
        error = null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Property')),
      body: ListView(
        children: [
          if (error != null) ListTile(title: Text(error!)),
          ListTile(
            title: const Text('Invite a manager'),
            subtitle: TextField(controller: phone, decoration: const InputDecoration(labelText: 'Phone')),
            trailing: FilledButton(onPressed: _invite, child: const Text('Invite')),
          ),
          ListTile(
            title: const Text('Claim ownership'),
            subtitle: const Text('A support admin confirms the claim.'),
            trailing: FilledButton(onPressed: _claim, child: const Text('Claim')),
          ),
          const ListTile(title: Text('Hired companies')),
          for (final hire in hires)
            ListTile(
              title: Text(hire['name'] as String),
              trailing: IconButton(onPressed: () => _unhire(hire['company_id'] as String), icon: const Icon(Icons.link_off)),
            ),
          for (final company in companies)
            if (!hires.any((hire) => hire['company_id'] == company['id']))
              ListTile(
                title: Text('Hire ${company['name']}'),
                trailing: IconButton(onPressed: () => _hire(company['id'] as String), icon: const Icon(Icons.add_link)),
              ),
          const ListTile(title: Text('Appliances')),
          for (final appliance in appliances)
            ListTile(
              title: Text('${appliance['make']} ${appliance['model']}'),
              subtitle: Text(appliance['serial'] as String? ?? ''),
              onTap: () => context.push('/appliances/${appliance['id']}?edit=1'),
            ),
          if (companies.isNotEmpty)
            ListTile(
              title: const Text('Send claim invite'),
              subtitle: const Text('For a draft created by an onboarding specialist.'),
              trailing: FilledButton(onPressed: _claimInvite, child: const Text('Send')),
            ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _addAppliance,
        icon: const Icon(Icons.kitchen),
        label: const Text('Appliance'),
      ),
    );
  }

  Future<void> _invite() async {
    try {
      final invite = await ref.read(apiProvider).inviteManager(widget.propertyId, phone.text.trim());
      if (mounted) {
        setState(() => error = 'Invite token: ${invite['token']}');
      }
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _claim() async {
    try {
      await ref.read(apiProvider).claimOwnership(widget.propertyId);
      if (mounted) setState(() => error = 'Claim filed.');
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _claimInvite() async {
    try {
      final invite = await ref.read(apiProvider).claimInvite(widget.propertyId, phone.text.trim());
      if (mounted) setState(() => error = 'Claim invite token: ${invite['token']}');
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _hire(String companyId) async {
    try {
      await ref.read(apiProvider).hire(widget.propertyId, companyId);
      await _load();
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _unhire(String companyId) async {
    try {
      await ref.read(apiProvider).unhire(widget.propertyId, companyId);
      await _load();
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  Future<void> _addAppliance() async {
    final body = await showDialog<Map<String, dynamic>>(context: context, builder: (context) => const _ApplianceDialog());
    if (body == null) return;
    try {
      await ref.read(apiProvider).createAppliance(widget.propertyId, body);
      await _load();
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }
}

class _ApplianceDialog extends StatefulWidget {
  const _ApplianceDialog();

  @override
  State<_ApplianceDialog> createState() => _ApplianceDialogState();
}

class _ApplianceDialogState extends State<_ApplianceDialog> {
  final category = TextEditingController(text: 'dryer');
  final make = TextEditingController();
  final model = TextEditingController();
  final serial = TextEditingController();

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Appliance'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(controller: category, decoration: const InputDecoration(labelText: 'Category')),
          TextField(controller: make, decoration: const InputDecoration(labelText: 'Make')),
          TextField(controller: model, decoration: const InputDecoration(labelText: 'Model')),
          TextField(controller: serial, decoration: const InputDecoration(labelText: 'Serial')),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(
          onPressed: () => Navigator.pop(context, {
            'category': category.text,
            'make': make.text,
            'model': model.text,
            'serial': serial.text,
          }),
          child: const Text('Save'),
        ),
      ],
    );
  }
}
