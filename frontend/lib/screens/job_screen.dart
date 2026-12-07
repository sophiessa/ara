// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api.dart';
import '../session.dart';

class JobScreen extends ConsumerStatefulWidget {
  const JobScreen({super.key, required this.requestId});
  final String requestId;

  @override
  ConsumerState<JobScreen> createState() => _JobScreenState();
}

class _JobScreenState extends ConsumerState<JobScreen> {
  Map<String, dynamic>? job;
  List<Map<String, dynamic>> technicians = [];
  String? technicianId;
  String? error;
  final summary = TextEditingController();
  final note = TextEditingController();
  final tax = TextEditingController(text: '0');
  String payment = 'unpaid';
  final lines = <_Line>[];

  @override
  void initState() {
    super.initState();
    lines.add(_Line());
    Future.microtask(_load);
  }

  @override
  void dispose() {
    summary.dispose();
    note.dispose();
    tax.dispose();
    for (final line in lines) {
      line.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loaded = await api.request(widget.requestId);
      final members = await api.members(loaded['company_id'] as String);
      if (!mounted) return;
      setState(() {
        job = loaded;
        technicians = members.where((row) => row['role'] == 'technician').toList();
        technicianId ??= technicians.isEmpty ? null : technicians.first['user_id'] as String;
        summary.text = loaded['work_summary'] as String? ?? '';
        note.text = loaded['internal_note'] as String? ?? '';
        error = null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final item = job;
    final me = ref.watch(sessionProvider).me;
    if (item == null) {
      return Scaffold(appBar: AppBar(title: const Text('Job')), body: Center(child: Text(error ?? 'Loading')));
    }
    final mine = item['assigned_technician_id'] == me?['id'];
    final open = item['status'] == 'assigned' || item['status'] == 'in_progress';
    return Scaffold(
      appBar: AppBar(title: Text(item['status'] as String)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(item['problem'] as String? ?? ''),
          Text(item['address_snapshot'] as String? ?? ''),
          Text('${item['make_snapshot']} ${item['model_snapshot']}'),
          if (error != null) Text(error!),
          const SizedBox(height: 12),
          OutlinedButton(
            onPressed: () => context.push('/appliances/${item['appliance_id']}?edit=0'),
            child: const Text('View appliance'),
          ),
          if (item['status'] == 'open' || item['status'] == 'assigned') ...[
            DropdownButton<String>(
              value: technicianId,
              hint: const Text('Technician'),
              items: [
                for (final tech in technicians)
                  DropdownMenuItem(value: tech['user_id'] as String, child: Text(tech['name'] as String)),
              ],
              onChanged: (value) => setState(() => technicianId = value),
            ),
            FilledButton(onPressed: _assign, child: const Text('Assign')),
          ],
          if (item['status'] == 'completed') ...[
            Text(item['work_summary'] as String? ?? ''),
            Text('Total \$${(item['total_cents'] ?? 0) / 100} · ${item['payment_status']}'),
            for (final line in (item['lines'] as List))
              Text('${line['description']} · \$${line['amount_cents'] / 100}'),
          ],
          if (mine && open) ...[
            const Divider(),
            const Text('Complete this job. A second save does not create another history event.'),
            TextField(controller: summary, decoration: const InputDecoration(labelText: 'Work summary')),
            TextField(controller: note, decoration: const InputDecoration(labelText: 'Internal note')),
            TextField(controller: tax, decoration: const InputDecoration(labelText: 'Tax, cents'), keyboardType: TextInputType.number),
            DropdownButton<String>(
              value: payment,
              items: const [
                DropdownMenuItem(value: 'unpaid', child: Text('Unpaid')),
                DropdownMenuItem(value: 'partial', child: Text('Partial')),
                DropdownMenuItem(value: 'paid', child: Text('Paid')),
                DropdownMenuItem(value: 'waived', child: Text('Waived')),
              ],
              onChanged: (value) => setState(() => payment = value ?? payment),
            ),
            for (final line in lines) _lineFields(line),
            TextButton(onPressed: () => setState(() => lines.add(_Line())), child: const Text('Add line')),
            FilledButton(onPressed: _complete, child: const Text('Complete')),
          ],
        ],
      ),
    );
  }

  Widget _lineFields(_Line line) {
    return Row(
      children: [
        Expanded(child: TextField(controller: line.description, decoration: const InputDecoration(labelText: 'Line'))),
        SizedBox(width: 80, child: TextField(controller: line.quantity, decoration: const InputDecoration(labelText: 'Qty'))),
        SizedBox(width: 100, child: TextField(controller: line.amount, decoration: const InputDecoration(labelText: 'Cents'))),
      ],
    );
  }

  Future<void> _assign() async {
    if (technicianId == null) return;
    try {
      await ref.read(apiProvider).assign(widget.requestId, technicianId!);
      await _load();
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }

  Future<void> _complete() async {
    try {
      await ref.read(apiProvider).complete(widget.requestId, {
        'work_summary': summary.text.trim(),
        'internal_note': note.text.trim(),
        'tax_cents': int.tryParse(tax.text.trim()) ?? 0,
        'payment_status': payment,
        'lines': [
          for (final line in lines)
            if (line.description.text.trim().isNotEmpty)
              {
                'kind': 'labor',
                'description': line.description.text.trim(),
                'quantity': line.quantity.text.trim(),
                'unit_amount_cents': int.tryParse(line.amount.text.trim()) ?? 0,
              },
        ],
      });
      await _load();
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }
}

class _Line {
  final description = TextEditingController();
  final quantity = TextEditingController(text: '1.00');
  final amount = TextEditingController(text: '0');

  void dispose() {
    description.dispose();
    quantity.dispose();
    amount.dispose();
  }
}
