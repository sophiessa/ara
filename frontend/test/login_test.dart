import 'package:ara/api.dart';
import 'package:ara/main.dart';
import 'package:ara/session.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

class FakeApi implements AraApi {
  final calls = <String>[];
  bool signedIn = false;

  @override
  Future<void> startOtp(String phone) async => calls.add('start:$phone');

  @override
  Future<Map<String, dynamic>> verifyOtp(String phone, String code, String name) async {
    calls.add('verify:$phone:$code');
    signedIn = true;
    return {'access_token': 'access', 'refresh_token': 'refresh', 'user_id': 'user-1'};
  }

  @override
  Future<Map<String, dynamic>> me() async => {'id': 'user-1', 'name': 'Jordan Hale', 'phone': '+15125550101', 'is_support_admin': false};

  @override
  Future<List<Map<String, dynamic>>> properties() async => [
        {'id': 'prop-1', 'name': 'Hale residence', 'kind': 'house', 'line1': '1842 Maple Street', 'status': 'active'},
      ];

  @override
  Future<List<Map<String, dynamic>>> companies() async => [
        {'id': 'co-1', 'name': 'Hill Country Home Service'},
      ];

  @override
  Future<List<Map<String, dynamic>>> companyRequests(String companyId) async => [
        {
          'id': 'req-1',
          'problem': 'No heat',
          'status': 'assigned',
          'address_snapshot': '1842 Maple Street, Austin, TX 78702',
        },
      ];

  @override
  Future<Map<String, dynamic>> refresh(String refreshToken) async => {'access_token': 'access', 'refresh_token': refreshToken};

  @override
  Future<Map<String, dynamic>> createProperty(Map<String, dynamic> body) => throw UnimplementedError();
  @override
  Future<List<Map<String, dynamic>>> appliances(String propertyId) async => [];
  @override
  Future<Map<String, dynamic>> appliance(String id) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> applianceByToken(String token) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> createAppliance(String propertyId, Map<String, dynamic> body) => throw UnimplementedError();
  @override
  Future<void> note(String applianceId, String body) async {}
  @override
  Future<List<Map<String, dynamic>>> events(String applianceId) async => [];
  @override
  Future<List<Map<String, dynamic>>> pictures(String applianceId) async => [];
  @override
  Future<List<int>> pictureBytes(String pictureId) async => [];
  @override
  Future<void> uploadPicture(String applianceId, List<int> bytes, String filename, {String? requestId}) async {}
  @override
  Future<List<Map<String, dynamic>>> hires(String propertyId) async => [];
  @override
  Future<void> hire(String propertyId, String companyId) async {}
  @override
  Future<void> unhire(String propertyId, String companyId) async {}
  @override
  Future<Map<String, dynamic>> createRequest(String propertyId, Map<String, dynamic> body) => throw UnimplementedError();
  @override
  Future<List<Map<String, dynamic>>> members(String companyId) async => [];
  @override
  Future<Map<String, dynamic>> request(String id) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> assign(String requestId, String technicianId) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> complete(String requestId, Map<String, dynamic> body) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> inviteManager(String propertyId, String phone) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> acceptInvite(String token) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> claimOwnership(String propertyId) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> createDraft(String companyId, Map<String, dynamic> body) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> claimInvite(String propertyId, String phone) => throw UnimplementedError();
  @override
  Future<List<Map<String, dynamic>>> catalog() async => [];
  @override
  Future<Map<String, dynamic>> catalogModel(String id) => throw UnimplementedError();
  @override
  Future<Map<String, dynamic>> createCatalog(Map<String, dynamic> body) => throw UnimplementedError();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('login sends a code then signs in', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final fake = FakeApi();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          apiProvider.overrideWithValue(fake),
          sessionProvider.overrideWith(SessionController.new),
        ],
        child: const AraApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Send code'), findsOneWidget);
    await tester.tap(find.text('Send code'));
    await tester.pumpAndSettle();
    expect(fake.calls.first, 'start:+15125550101');
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Hale residence'), findsOneWidget);
    expect(find.text('Jobs'), findsOneWidget);
  });

  testWidgets('job queue opens from the switch', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final fake = FakeApi();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [apiProvider.overrideWithValue(fake)],
        child: const AraApp(),
      ),
    );
    await tester.pump();
    // Stay signed out until we push a signed-in session through the login path.
    await tester.tap(find.text('Send code'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Jobs'));
    await tester.pumpAndSettle();
    expect(find.text('No heat'), findsOneWidget);
  });
}
