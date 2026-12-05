import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:market_telemetry/app.dart';
import 'package:market_telemetry/core/api_client.dart';
import 'package:market_telemetry/core/retry.dart';
import 'package:market_telemetry/models/json.dart';
import 'package:market_telemetry/providers/providers.dart';

String fixtureText(String name) => File('test/fixtures/$name.json').readAsStringSync();

Json fixture(String name) => jsonDecode(fixtureText(name)) as Json;

const testBaseUrl = 'http://api.test/api/v1';

final fixtureRoutes = <String, String>{
  '/api/v1/health': 'health',
  '/api/v1/market/summary': 'market_summary',
  '/api/v1/market/chart': 'spy_chart_1d',
  '/api/v1/market/movers': 'movers',
  '/api/v1/market/breadth': 'breadth',
  '/api/v1/market/heatmap': 'heatmap',
  '/api/v1/companies/AAPL/chart?compare': 'aapl_chart_1m_compare',
  '/api/v1/companies': 'companies_page',
  '/api/v1/companies/sectors': 'sectors',
  '/api/v1/companies/AAPL': 'company_aapl',
  '/api/v1/companies/AAPL/chart': 'aapl_chart_1m',
  '/api/v1/companies/KVUE': 'company_kvue',
  '/api/v1/companies/KVUE/chart': 'kvue_chart_1d',
};

class FakeBackend {
  FakeBackend({this.overrides = const {}, this.delays = const {}, Set<String> failing = const {}})
    : failing = {...failing};

  final Map<String, Json> overrides;
  final Map<String, Duration> delays;
  final Set<String> failing;
  final requests = <Uri>[];

  Iterable<Uri> requestsTo(String path) => requests.where((u) => u.path == '/api/v1$path');

  http.Client get client => MockClient((request) async {
    requests.add(request.url);
    final delay = delays[request.url.path];
    if (delay != null) await Future<void>.delayed(delay);
    if (failing.contains(request.url.path)) return http.Response('', 503);
    final compare = request.url.queryParameters['compare'] == 'true';
    final override = overrides[request.url.path];
    if (override != null) {
      return http.Response(
        jsonEncode(override),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    final name = fixtureRoutes[compare ? '${request.url.path}?compare' : request.url.path];
    if (name == null) {
      return http.Response(fixtureText('error_404'), 404);
    }
    return http.Response(fixtureText(name), 200, headers: {'content-type': 'application/json'});
  });
}

Future<FakeBackend> pumpApp(
  WidgetTester tester, {
  Size size = const Size(1280, 900),
  Map<String, Json> overrides = const {},
  Map<String, Duration> delays = const {},
  Set<String> failing = const {},
  bool settle = true,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  final backend = FakeBackend(overrides: overrides, delays: delays, failing: failing);
  await tester.pumpWidget(
    ProviderScope(
      retry: apiRetry,
      overrides: [
        apiClientProvider.overrideWithValue(
          ApiClient(baseUrl: testBaseUrl, httpClient: backend.client),
        ),
      ],
      child: const MarketTelemetryApp(),
    ),
  );
  if (settle) await tester.pumpAndSettle();
  return backend;
}

Json marketSummaryWith({required bool open}) => {...fixture('market_summary'), 'market_open': open};
