import 'package:dio/dio.dart';

class ApiException implements Exception {
  ApiException(this.message);
  final String message;
  @override
  String toString() => message;
}

abstract class AraApi {
  Future<void> startOtp(String phone);
  Future<Map<String, dynamic>> verifyOtp(String phone, String code, String name);
  Future<Map<String, dynamic>> refresh(String refreshToken);
  Future<Map<String, dynamic>> me();
  Future<List<Map<String, dynamic>>> properties();
  Future<Map<String, dynamic>> createProperty(Map<String, dynamic> body);
  Future<List<Map<String, dynamic>>> appliances(String propertyId);
  Future<Map<String, dynamic>> appliance(String id);
  Future<Map<String, dynamic>> applianceByToken(String token);
  Future<Map<String, dynamic>> createAppliance(String propertyId, Map<String, dynamic> body);
  Future<void> note(String applianceId, String body);
  Future<List<Map<String, dynamic>>> events(String applianceId);
  Future<List<Map<String, dynamic>>> pictures(String applianceId);
  Future<List<int>> pictureBytes(String pictureId);
  Future<void> uploadPicture(String applianceId, List<int> bytes, String filename, {String? requestId});
  Future<List<Map<String, dynamic>>> hires(String propertyId);
  Future<void> hire(String propertyId, String companyId);
  Future<void> unhire(String propertyId, String companyId);
  Future<Map<String, dynamic>> createRequest(String propertyId, Map<String, dynamic> body);
  Future<List<Map<String, dynamic>>> companies();
  Future<List<Map<String, dynamic>>> members(String companyId);
  Future<List<Map<String, dynamic>>> companyRequests(String companyId);
  Future<Map<String, dynamic>> request(String id);
  Future<Map<String, dynamic>> assign(String requestId, String technicianId);
  Future<Map<String, dynamic>> complete(String requestId, Map<String, dynamic> body);
  Future<Map<String, dynamic>> inviteManager(String propertyId, String phone);
  Future<Map<String, dynamic>> acceptInvite(String token);
  Future<Map<String, dynamic>> claimOwnership(String propertyId);
  Future<Map<String, dynamic>> createDraft(String companyId, Map<String, dynamic> body);
  Future<Map<String, dynamic>> claimInvite(String propertyId, String phone);
  Future<List<Map<String, dynamic>>> catalog();
  Future<Map<String, dynamic>> catalogModel(String id);
  Future<Map<String, dynamic>> createCatalog(Map<String, dynamic> body);
}

class DioAraApi implements AraApi {
  DioAraApi({required this.baseUrl, required this.token});

  final String baseUrl;
  String? token;

  Dio get _dio {
    return Dio(
      BaseOptions(
        baseUrl: baseUrl,
        headers: {if (token != null) 'Authorization': 'Bearer $token'},
      ),
    );
  }

  Future<T> _send<T>(Future<Response<dynamic>> call) async {
    try {
      final response = await call;
      return response.data as T;
    } on DioException catch (error) {
      final data = error.response?.data;
      final detail = data is Map ? data['detail'] : null;
      throw ApiException(detail?.toString() ?? error.message ?? 'Request failed');
    }
  }

  List<Map<String, dynamic>> _list(dynamic data) {
    return (data as List).cast<Map<String, dynamic>>();
  }

  @override
  Future<void> startOtp(String phone) => _send(_dio.post('/auth/otp/start', data: {'phone': phone}));

  @override
  Future<Map<String, dynamic>> verifyOtp(String phone, String code, String name) {
    return _send(_dio.post('/auth/otp/verify', data: {'phone': phone, 'code': code, 'name': name}));
  }

  @override
  Future<Map<String, dynamic>> refresh(String refreshToken) {
    return _send(_dio.post('/auth/refresh', data: {'refresh_token': refreshToken}));
  }

  @override
  Future<Map<String, dynamic>> me() => _send(_dio.get('/me'));

  @override
  Future<List<Map<String, dynamic>>> properties() async => _list(await _send(_dio.get('/properties')));

  @override
  Future<Map<String, dynamic>> createProperty(Map<String, dynamic> body) {
    return _send(_dio.post('/properties', data: body));
  }

  @override
  Future<List<Map<String, dynamic>>> appliances(String propertyId) async {
    return _list(await _send(_dio.get('/properties/$propertyId/appliances')));
  }

  @override
  Future<Map<String, dynamic>> appliance(String id) => _send(_dio.get('/appliances/$id'));

  @override
  Future<Map<String, dynamic>> applianceByToken(String token) {
    return _send(_dio.get('/appliances/by-token/$token'));
  }

  @override
  Future<Map<String, dynamic>> createAppliance(String propertyId, Map<String, dynamic> body) {
    return _send(_dio.post('/properties/$propertyId/appliances', data: body));
  }

  @override
  Future<void> note(String applianceId, String body) async {
    await _send(_dio.post('/appliances/$applianceId/notes', data: {'body': body}));
  }

  @override
  Future<List<Map<String, dynamic>>> events(String applianceId) async {
    return _list(await _send(_dio.get('/appliances/$applianceId/events')));
  }

  @override
  Future<List<Map<String, dynamic>>> pictures(String applianceId) async {
    return _list(await _send(_dio.get('/appliances/$applianceId/pictures')));
  }

  @override
  Future<List<int>> pictureBytes(String pictureId) async {
    final response = await _dio.get<List<int>>(
      '/pictures/$pictureId/file',
      options: Options(responseType: ResponseType.bytes),
    );
    return response.data ?? [];
  }

  @override
  Future<void> uploadPicture(String applianceId, List<int> bytes, String filename, {String? requestId}) async {
    final form = FormData.fromMap({
      'caption': '',
      if (requestId != null) 'service_request_id': requestId,
      'file': MultipartFile.fromBytes(bytes, filename: filename),
    });
    await _send(_dio.post('/appliances/$applianceId/pictures', data: form));
  }

  @override
  Future<List<Map<String, dynamic>>> hires(String propertyId) async {
    return _list(await _send(_dio.get('/properties/$propertyId/hires')));
  }

  @override
  Future<void> hire(String propertyId, String companyId) async {
    await _send(_dio.post('/properties/$propertyId/hires', data: {'company_id': companyId}));
  }

  @override
  Future<void> unhire(String propertyId, String companyId) async {
    await _send(_dio.delete('/properties/$propertyId/hires/$companyId'));
  }

  @override
  Future<Map<String, dynamic>> createRequest(String propertyId, Map<String, dynamic> body) {
    return _send(_dio.post('/properties/$propertyId/requests', data: body));
  }

  @override
  Future<List<Map<String, dynamic>>> companies() async => _list(await _send(_dio.get('/companies')));

  @override
  Future<List<Map<String, dynamic>>> members(String companyId) async {
    return _list(await _send(_dio.get('/companies/$companyId/members')));
  }

  @override
  Future<List<Map<String, dynamic>>> companyRequests(String companyId) async {
    return _list(await _send(_dio.get('/companies/$companyId/requests')));
  }

  @override
  Future<Map<String, dynamic>> request(String id) => _send(_dio.get('/requests/$id'));

  @override
  Future<Map<String, dynamic>> assign(String requestId, String technicianId) {
    return _send(_dio.post('/requests/$requestId/assign', data: {'technician_id': technicianId}));
  }

  @override
  Future<Map<String, dynamic>> complete(String requestId, Map<String, dynamic> body) {
    return _send(_dio.post('/requests/$requestId/complete', data: body));
  }

  @override
  Future<Map<String, dynamic>> inviteManager(String propertyId, String phone) {
    return _send(_dio.post('/properties/$propertyId/invites', data: {'phone': phone}));
  }

  @override
  Future<Map<String, dynamic>> acceptInvite(String token) => _send(_dio.post('/invites/$token/accept'));

  @override
  Future<Map<String, dynamic>> claimOwnership(String propertyId) {
    return _send(_dio.post('/properties/$propertyId/ownership-claims'));
  }

  @override
  Future<Map<String, dynamic>> createDraft(String companyId, Map<String, dynamic> body) {
    return _send(_dio.post('/companies/$companyId/draft-properties', data: body));
  }

  @override
  Future<Map<String, dynamic>> claimInvite(String propertyId, String phone) {
    return _send(_dio.post('/properties/$propertyId/claim-invites', data: {'phone': phone}));
  }

  @override
  Future<List<Map<String, dynamic>>> catalog() async => _list(await _send(_dio.get('/catalog/models')));

  @override
  Future<Map<String, dynamic>> catalogModel(String id) => _send(_dio.get('/catalog/models/$id'));

  @override
  Future<Map<String, dynamic>> createCatalog(Map<String, dynamic> body) {
    return _send(_dio.post('/catalog/models', data: body));
  }
}
