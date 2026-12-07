// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'router.dart';

class AraApp extends ConsumerWidget {
  const AraApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(routerProvider);
    return MaterialApp.router(
      title: 'Ara',
      theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F4B3A)), useMaterial3: true),
      routerConfig: router,
    );
  }
}

void main() {
  runApp(const ProviderScope(child: AraApp()));
}
