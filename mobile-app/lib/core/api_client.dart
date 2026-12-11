import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'config.dart';

class ApiException implements Exception {
  ApiException(this.status, this.code, this.message, [this.data]);
  final int status;
  final String code;
  final String message;
  final Map<String, dynamic>? data;

  @override
  String toString() => message;
}

/// Thin REST client for the FoodSave Kuwait API. The token is kept in the
/// platform keystore (Keychain / Android Keystore) via flutter_secure_storage.
class ApiClient {
  ApiClient({http.Client? client}) : _http = client ?? http.Client();

  final http.Client _http;
  final _storage = const FlutterSecureStorage();
  String? _token;

  String? get token => _token;
  bool get isSignedIn => _token != null;

  Future<void> loadToken() async {
    _token = await _storage.read(key: 'token');
  }

  Future<void> saveToken(String? t) async {
    _token = t;
    if (t == null) {
      await _storage.delete(key: 'token');
    } else {
      await _storage.write(key: 'token', value: t);
    }
  }

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final q = query?.map((k, v) => MapEntry(k, '$v'))
      ?..removeWhere((k, v) => v == 'null' || v.isEmpty);
    return Uri.parse('${AppConfig.apiBase}/api/v1$path').replace(queryParameters: q);
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  Future<Map<String, dynamic>> _handle(http.Response r) async {
    final body = r.body.isEmpty ? <String, dynamic>{} : jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
    if (r.statusCode >= 200 && r.statusCode < 300) return body;
    final err = (body['error'] as Map?)?.cast<String, dynamic>() ?? {};
    if (r.statusCode == 401) await saveToken(null);
    throw ApiException(r.statusCode, err['code'] as String? ?? 'error',
        err['message'] as String? ?? 'Something went wrong', err);
  }

  Future<Map<String, dynamic>> get(String path, [Map<String, dynamic>? query]) async =>
      _handle(await _http.get(_uri(path, query), headers: _headers).timeout(const Duration(seconds: 20)));

  Future<Map<String, dynamic>> post(String path, [Map<String, dynamic>? body]) async => _handle(await _http
      .post(_uri(path), headers: _headers, body: jsonEncode(body ?? {}))
      .timeout(const Duration(seconds: 20)));

  Future<Map<String, dynamic>> patch(String path, [Map<String, dynamic>? body, Map<String, dynamic>? query]) async =>
      _handle(await _http
          .patch(_uri(path, query), headers: _headers, body: jsonEncode(body ?? {}))
          .timeout(const Duration(seconds: 20)));

  Future<Map<String, dynamic>> delete(String path, [Map<String, dynamic>? query]) async =>
      _handle(await _http.delete(_uri(path, query), headers: _headers).timeout(const Duration(seconds: 20)));

  /// Mock-gateway completion (local demo only). In production the app opens the
  /// provider-hosted payment page and the backend receives a signed webhook.
  Future<void> completeMockPayment(String providerRef, {bool approve = true}) async {
    final uri = Uri.parse('${AppConfig.apiBase}/pay/mock/$providerRef/complete?status=${approve ? 'CAPTURED' : 'FAILED'}');
    await _http.post(uri);
  }
}
