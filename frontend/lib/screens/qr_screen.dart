// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api.dart';
import '../session.dart';

class QrScreen extends ConsumerStatefulWidget {
  const QrScreen({super.key, required this.token});
  final String token;

  @override
  ConsumerState<QrScreen> createState() => _QrScreenState();
}

class _QrScreenState extends ConsumerState<QrScreen> {
  Map<String, dynamic>? appliance;
  List<Map<String, dynamic>> hires = [];
  String? companyId;
  String? error;
  final problem = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  @override
  void dispose() {
    problem.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loaded = await api.applianceByToken(widget.token);
      final propertyId = loaded['current_property_id'] as String?;
      final loadedHires = propertyId == null ? <Map<String, dynamic>>[] : await api.hires(propertyId);
      if (!mounted) return;
      setState(() {
        appliance = loaded;
        hires = loadedHires;
        companyId = loadedHires.length == 1 ? loadedHires.first['company_id'] as String : null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final item = appliance;
    return Scaffold(
      appBar: AppBar(title: const Text('Appliance sticker')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: item == null
            ? Text(error ?? 'Loading')
            : Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${item['make']} ${item['model']}', style: Theme.of(context).textTheme.titleLarge),
                  if (error != null) Text(error!),
                  TextField(controller: problem, decoration: const InputDecoration(labelText: 'What needs service?')),
                  DropdownButton<String>(
                    value: companyId,
                    hint: const Text('Company'),
                    items: [
                      for (final hire in hires)
                        DropdownMenuItem(value: hire['company_id'] as String, child: Text(hire['name'] as String)),
                    ],
                    onChanged: (value) => setState(() => companyId = value),
                  ),
                  FilledButton(onPressed: _send, child: const Text('Send request')),
                  TextButton(
                    onPressed: () => context.push('/appliances/${item['id']}?edit=1'),
                    child: const Text('Open record'),
                  ),
                ],
              ),
      ),
    );
  }

  Future<void> _send() async {
    final item = appliance;
    final propertyId = item?['current_property_id'] as String?;
    if (item == null || propertyId == null || companyId == null) return;
    try {
      await ref.read(apiProvider).createRequest(propertyId, {
        'appliance_id': item['id'],
        'company_id': companyId,
        'problem': problem.text.trim(),
        'source': 'qr',
      });
      if (mounted) setState(() => error = 'Request sent.');
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }
}
