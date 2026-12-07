import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';

const apiBase = String.fromEnvironment('API_BASE', defaultValue: 'http://127.0.0.1:8000');

class Session {
  const Session({this.accessToken, this.refreshToken, this.me});

  final String? accessToken;
  final String? refreshToken;
  final Map<String, dynamic>? me;

  bool get signedIn => accessToken != null;
}

class SessionController extends Notifier<Session> {
  @override
  Session build() => const Session();

  Future<void> restore() async {
    final prefs = await SharedPreferences.getInstance();
    final refreshToken = prefs.getString('ara.refresh');
    if (refreshToken == null) return;
    final tokens = await DioAraApi(baseUrl: apiBase, token: null).refresh(refreshToken);
    await _store(tokens['access_token'] as String, tokens['refresh_token'] as String);
  }

  Future<void> signIn(String phone, String code, String name) async {
    final tokens = await ref.read(apiProvider).verifyOtp(phone, code, name);
    await _store(tokens['access_token'] as String, tokens['refresh_token'] as String);
  }

  Future<void> sendCode(String phone) async {
    await ref.read(apiProvider).startOtp(phone);
  }

  Future<void> _store(String access, String refresh) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('ara.access', access);
    await prefs.setString('ara.refresh', refresh);
    state = Session(accessToken: access, refreshToken: refresh);
    final me = await ref.read(apiProvider).me();
    state = Session(accessToken: access, refreshToken: refresh, me: me);
  }

  Future<void> signOut() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('ara.access');
    await prefs.remove('ara.refresh');
    state = const Session();
  }
}

final sessionProvider = NotifierProvider<SessionController, Session>(SessionController.new);

final apiProvider = Provider<AraApi>((ref) {
  final token = ref.watch(sessionProvider).accessToken;
  return DioAraApi(baseUrl: apiBase, token: token);
});
