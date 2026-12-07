// The current Flutter SDK flags this import while its replacement package is not available to apps.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api.dart';
import '../session.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final phone = TextEditingController(text: '+15125550101');
  final code = TextEditingController(text: '424242');
  final name = TextEditingController();
  String? error;
  bool busy = false;
  bool codeSent = false;

  @override
  void dispose() {
    phone.dispose();
    code.dispose();
    name.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await ref.read(sessionProvider.notifier).sendCode(phone.text.trim());
      setState(() => codeSent = true);
    } on ApiException catch (err) {
      setState(() => error = err.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _signIn() async {
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await ref.read(sessionProvider.notifier).signIn(phone.text.trim(), code.text.trim(), name.text.trim());
    } on ApiException catch (err) {
      setState(() => error = err.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: ListView(
            padding: const EdgeInsets.all(24),
            children: [
              Text('Ara', style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 8),
              const Text('Sign in with the phone number on your account. In development the code is 424242.'),
              const SizedBox(height: 24),
              TextField(controller: phone, decoration: const InputDecoration(labelText: 'Phone'), keyboardType: TextInputType.phone),
              TextField(controller: name, decoration: const InputDecoration(labelText: 'Name, if this is a new account')),
              if (codeSent) TextField(controller: code, decoration: const InputDecoration(labelText: 'Code')),
              if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: busy ? null : (codeSent ? _signIn : _send),
                child: Text(busy ? 'Please wait' : (codeSent ? 'Sign in' : 'Send code')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
