// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api.dart';
import '../session.dart';

class AdminScreen extends ConsumerStatefulWidget {
  const AdminScreen({super.key});

  @override
  ConsumerState<AdminScreen> createState() => _AdminScreenState();
}

class _AdminScreenState extends ConsumerState<AdminScreen> {
  List<Map<String, dynamic>> companies = [];
  List<Map<String, dynamic>> models = [];
  String? error;
  final manufacturer = TextEditingController();
  final modelNumber = TextEditingController();
  final category = TextEditingController(text: 'dryer');
  final quote = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  @override
  void dispose() {
    manufacturer.dispose();
    modelNumber.dispose();
    category.dispose();
    quote.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loadedCompanies = await api.companies();
      final loadedModels = await api.catalog();
      if (!mounted) return;
      setState(() {
        companies = loadedCompanies;
        models = loadedModels;
        error = null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Support admin')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (error != null) Text(error!),
          const Text('Companies'),
          for (final company in companies) ListTile(title: Text(company['name'] as String)),
          const Divider(),
          const Text('Catalog'),
          TextField(controller: manufacturer, decoration: const InputDecoration(labelText: 'Manufacturer')),
          TextField(controller: modelNumber, decoration: const InputDecoration(labelText: 'Model number')),
          TextField(controller: category, decoration: const InputDecoration(labelText: 'Category')),
          TextField(controller: quote, decoration: const InputDecoration(labelText: 'Average quote, cents')),
          FilledButton(onPressed: _save, child: const Text('Add catalog model')),
          for (final model in models)
            ListTile(
              title: Text('${model['manufacturer']} ${model['model_number']}'),
              subtitle: Text('Typical \$${(model['average_quote_cents'] ?? 0) / 100}'),
            ),
        ],
      ),
    );
  }

  Future<void> _save() async {
    try {
      await ref.read(apiProvider).createCatalog({
        'manufacturer': manufacturer.text.trim(),
        'model_number': modelNumber.text.trim(),
        'category': category.text.trim(),
        'average_quote_cents': int.tryParse(quote.text.trim()),
      });
      await _load();
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }
}
