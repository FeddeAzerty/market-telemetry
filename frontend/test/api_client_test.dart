import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:market_telemetry/core/api_client.dart';
import 'package:market_telemetry/core/retry.dart';

ApiClient clientReturning(
  http.Response Function(http.Request) handler, {
  Duration timeout = const Duration(seconds: 10),
}) => ApiClient(
  baseUrl: 'http://api.test/api/v1/',
  httpClient: MockClient((request) async => handler(request)),
  timeout: timeout,
);

void main() {
  group('ApiClient', () {
    test('builds URLs and drops empty query parameters', () {
      final client = ApiClient(baseUrl: 'http://api.test/api/v1/');

      final uri = client.uriFor('/companies', {'search': '', 'sector': null, 'page': 2});

      expect(uri.toString(), 'http://api.test/api/v1/companies?page=2');
    });

    test('decodes JSON including non-ASCII text', () async {
      final client = clientReturning(
        (_) => http.Response.bytes(utf8.encode('{"name":"Brown–Forman"}'), 200),
      );

      expect(await client.getJson('/x'), {'name': 'Brown–Forman'});
    });

    test('turns API error detail into an ApiException', () async {
      final client = clientReturning(
        (_) => http.Response('{"detail":"Unknown symbol: NOPE"}', 404),
      );

      await expectLater(
        client.getJson('/companies/NOPE'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.message, 'message', 'Unknown symbol: NOPE')
              .having((e) => e.isNotFound, 'isNotFound', isTrue),
        ),
      );
    });

    test('falls back to a generic message for non-JSON errors', () async {
      final client = clientReturning((_) => http.Response('<html>Bad gateway</html>', 502));

      await expectLater(
        client.getJson('/x'),
        throwsA(isA<ApiException>().having((e) => e.message, 'message', 'Request failed (502).')),
      );
    });

    test('maps network failures to a friendly message', () async {
      final client = ApiClient(
        baseUrl: 'http://api.test',
        httpClient: MockClient((_) async => throw http.ClientException('refused')),
      );

      await expectLater(
        client.getJson('/x'),
        throwsA(
          isA<ApiException>().having((e) => e.message, 'message', 'Could not reach the server.'),
        ),
      );
    });

    test('a per-request timeout replaces the default one', () async {
      final client = ApiClient(
        baseUrl: 'http://api.test',
        timeout: const Duration(milliseconds: 10),
        httpClient: MockClient((_) async {
          await Future<void>.delayed(const Duration(milliseconds: 50));
          return http.Response('{"ok": true}', 200);
        }),
      );

      expect(await client.getJson('/x', const {}, const Duration(seconds: 1)), {'ok': true});
      await expectLater(
        client.getJson('/x'),
        throwsA(isA<ApiException>().having((e) => e.timedOut, 'timedOut', isTrue)),
      );
    });

    test('times out slow responses', () async {
      final client = ApiClient(
        baseUrl: 'http://api.test',
        timeout: const Duration(milliseconds: 10),
        httpClient: MockClient((_) async {
          await Future<void>.delayed(const Duration(milliseconds: 200));
          return http.Response('{}', 200);
        }),
      );

      await expectLater(
        client.getJson('/x'),
        throwsA(isA<ApiException>().having((e) => e.statusCode, 'statusCode', isNull)),
      );
    });
  });

  group('wakeRetry', () {
    test('does not repeat a request that already waited the full wake-up time', () {
      expect(wakeRetry(0, const ApiException('slow', timedOut: true)), isNull);
      expect(
        wakeRetry(0, const ApiException('down', statusCode: 503)),
        const Duration(milliseconds: 500),
      );
    });
  });

  group('apiRetry', () {
    test('retries server and network errors with growing delays', () {
      const error = ApiException('down', statusCode: 503);

      expect(apiRetry(0, error), const Duration(milliseconds: 500));
      expect(apiRetry(1, error), const Duration(milliseconds: 1000));
      expect(apiRetry(2, const ApiException('offline')), const Duration(milliseconds: 2000));
      expect(apiRetry(maxRetries, error), isNull);
    });

    test('never retries client errors or programming errors', () {
      expect(apiRetry(0, const ApiException('nope', statusCode: 404)), isNull);
      expect(apiRetry(0, const ApiException('bad', statusCode: 422)), isNull);
      expect(apiRetry(0, StateError('bug')), isNull);
    });
  });
}
