// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'screens/admin_screen.dart';
import 'screens/appliance_screen.dart';
import 'screens/home_screen.dart';
import 'screens/job_screen.dart';
import 'screens/login_screen.dart';
import 'screens/property_screen.dart';
import 'screens/qr_screen.dart';
import 'session.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier<int>(0);
  ref.listen(sessionProvider, (_, __) => refresh.value++);
  ref.onDispose(refresh.dispose);
  return GoRouter(
    refreshListenable: refresh,
    initialLocation: '/',
    redirect: (context, state) {
      final signedIn = ref.read(sessionProvider).signedIn;
      final loggingIn = state.matchedLocation == '/login';
      if (!signedIn) return loggingIn ? null : '/login';
      if (loggingIn) return '/';
      return null;
    },
    routes: [
      GoRoute(path: '/login', builder: (context, state) => const LoginScreen()),
      GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
      GoRoute(
        path: '/properties/:id',
        builder: (context, state) => PropertyScreen(propertyId: state.pathParameters['id']!),
      ),
      GoRoute(
        path: '/appliances/:id',
        builder: (context, state) => ApplianceScreen(
          applianceId: state.pathParameters['id']!,
          allowEdits: state.uri.queryParameters['edit'] != '0',
        ),
      ),
      GoRoute(
        path: '/requests/:id',
        builder: (context, state) => JobScreen(requestId: state.pathParameters['id']!),
      ),
      GoRoute(path: '/admin', builder: (context, state) => const AdminScreen()),
      GoRoute(
        path: '/a/:token',
        builder: (context, state) => QrScreen(token: state.pathParameters['token']!),
      ),
    ],
  );
});
