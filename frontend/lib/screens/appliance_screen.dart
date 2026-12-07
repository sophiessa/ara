import 'dart:typed_data';

// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../api.dart';
import '../session.dart';

class ApplianceScreen extends ConsumerStatefulWidget {
  const ApplianceScreen({super.key, required this.applianceId, this.allowEdits = true});
  final String applianceId;
  final bool allowEdits;

  @override
  ConsumerState<ApplianceScreen> createState() => _ApplianceScreenState();
}

class _ApplianceScreenState extends ConsumerState<ApplianceScreen> {
  Map<String, dynamic>? appliance;
  List<Map<String, dynamic>> events = [];
  List<Map<String, dynamic>> pictures = [];
  List<Map<String, dynamic>> hires = [];
  Map<String, dynamic>? catalog;
  final Map<String, List<int>> bytes = {};
  String? error;
  final note = TextEditingController();
  final problem = TextEditingController();
  String? companyId;

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  @override
  void dispose() {
    note.dispose();
    problem.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final api = ref.read(apiProvider);
    try {
      final loaded = await api.appliance(widget.applianceId);
      final loadedEvents = await api.events(widget.applianceId);
      final loadedPictures = await api.pictures(widget.applianceId);
      final propertyId = loaded['current_property_id'] as String?;
      final loadedHires = propertyId == null ? <Map<String, dynamic>>[] : await api.hires(propertyId);
      Map<String, dynamic>? loadedCatalog;
      final modelId = loaded['appliance_model_id'] as String?;
      if (modelId != null) loadedCatalog = await api.catalogModel(modelId);
      final loadedBytes = <String, List<int>>{};
      for (final picture in loadedPictures) {
        loadedBytes[picture['id'] as String] = await api.pictureBytes(picture['id'] as String);
      }
      if (!mounted) return;
      setState(() {
        appliance = loaded;
        events = loadedEvents;
        pictures = loadedPictures;
        hires = loadedHires;
        catalog = loadedCatalog;
        bytes
          ..clear()
          ..addAll(loadedBytes);
        companyId ??= loadedHires.length == 1 ? loadedHires.first['company_id'] as String : null;
        error = null;
      });
    } on ApiException catch (err) {
      if (mounted) setState(() => error = err.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final item = appliance;
    if (item == null) {
      return Scaffold(appBar: AppBar(title: const Text('Appliance')), body: Center(child: Text(error ?? 'Loading')));
    }
    return Scaffold(
      appBar: AppBar(title: Text('${item['make']} ${item['model']}')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text('${item['category']} · ${item['serial'] ?? ''}'),
          if (error != null) Text(error!),
          if (catalog != null) ...[
            const SizedBox(height: 12),
            Text('Catalog ${catalog!['manufacturer']} ${catalog!['model_number']}'),
            Text('Typical repair \$${(catalog!['average_quote_cents'] ?? 0) / 100} · difficulty ${catalog!['average_repair_difficulty'] ?? '-'}'),
            for (final issue in (catalog!['issues'] as List? ?? []))
              Text('Common issue: ${issue['title']}'),
          ],
          const SizedBox(height: 12),
          const Text('Pictures'),
          for (final picture in pictures)
            if (bytes[picture['id']] != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Image.memory(Uint8List.fromList(bytes[picture['id']]!), height: 160, fit: BoxFit.cover),
              ),
          if (widget.allowEdits)
            OutlinedButton(onPressed: _addPhoto, child: const Text('Add picture')),
          const SizedBox(height: 12),
          const Text('History'),
          for (final event in events)
            ListTile(title: Text(event['event_type'] as String), subtitle: Text(event['occurred_at'] as String)),
          if (widget.allowEdits) ...[
            TextField(controller: note, decoration: const InputDecoration(labelText: 'Note')),
            FilledButton(onPressed: _saveNote, child: const Text('Save note')),
            const Divider(),
            TextField(controller: problem, decoration: const InputDecoration(labelText: 'What needs service?')),
            DropdownButton<String>(
              value: companyId,
              hint: const Text('Hired company'),
              items: [
                for (final hire in hires)
                  DropdownMenuItem(value: hire['company_id'] as String, child: Text(hire['name'] as String)),
              ],
              onChanged: (value) => setState(() => companyId = value),
            ),
            FilledButton(onPressed: _request, child: const Text('Request service')),
          ],
        ],
      ),
    );
  }

  Future<void> _saveNote() async {
    try {
      await ref.read(apiProvider).note(widget.applianceId, note.text.trim());
      note.clear();
      await _load();
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }

  Future<void> _request() async {
    final propertyId = appliance?['current_property_id'] as String?;
    if (propertyId == null || companyId == null) return;
    try {
      await ref.read(apiProvider).createRequest(propertyId, {
        'appliance_id': widget.applianceId,
        'company_id': companyId,
        'problem': problem.text.trim(),
        'source': 'dashboard',
      });
      if (mounted) setState(() => error = 'Request sent.');
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }

  Future<void> _addPhoto() async {
    final picked = await ImagePicker().pickImage(source: ImageSource.gallery);
    if (picked == null) return;
    final data = await picked.readAsBytes();
    try {
      await ref.read(apiProvider).uploadPicture(widget.applianceId, data, picked.name);
      await _load();
    } on ApiException catch (err) {
      setState(() => error = err.message);
    }
  }
}
