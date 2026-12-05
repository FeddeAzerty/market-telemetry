import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode, this.timedOut = false});

  final String message;
  final int? statusCode;
  final bool timedOut;

  bool get isClientError => statusCode != null && statusCode! >= 400 && statusCode! < 500;

  bool get isNotFound => statusCode == 404;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({
    required String baseUrl,
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 10),
  }) : _baseUrl = baseUrl.endsWith('/') ? baseUrl.substring(0, baseUrl.length - 1) : baseUrl,
       _http = httpClient ?? http.Client();

  final String _baseUrl;
  final http.Client _http;
  final Duration timeout;

  Uri uriFor(String path, [Map<String, Object?> query = const {}]) {
    final params = <String, String>{
      for (final entry in query.entries)
        if (entry.value != null && '${entry.value}'.isNotEmpty) entry.key: '${entry.value}',
    };
    final uri = Uri.parse('$_baseUrl$path');
    return params.isEmpty ? uri : uri.replace(queryParameters: params);
  }

  Future<Object?> getJson(
    String path, [
    Map<String, Object?> query = const {},
    Duration? timeout,
  ]) async {
    final http.Response response;
    try {
      response = await _http
          .get(uriFor(path, query), headers: {'Accept': 'application/json'})
          .timeout(timeout ?? this.timeout);
    } on TimeoutException {
      throw const ApiException('The server took too long to respond.', timedOut: true);
    } on http.ClientException {
      throw const ApiException('Could not reach the server.');
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return jsonDecode(utf8.decode(response.bodyBytes));
    }
    throw ApiException(
      _errorDetail(response) ?? 'Request failed (${response.statusCode}).',
      statusCode: response.statusCode,
    );
  }

  String? _errorDetail(http.Response response) {
    try {
      final body = jsonDecode(utf8.decode(response.bodyBytes));
      if (body is Map<String, Object?> && body['detail'] is String) {
        return body['detail'] as String;
      }
    } on FormatException {
      return null;
    }
    return null;
  }

  void close() => _http.close();
}
