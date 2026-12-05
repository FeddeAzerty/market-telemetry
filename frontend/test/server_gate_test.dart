import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/screens/dashboard/dashboard_screen.dart';

import 'helpers.dart';

const health = '/api/v1/health';

void main() {
  testWidgets('tells the visitor the server is waking up when it is slow to answer', (
    tester,
  ) async {
    await pumpApp(tester, delays: {health: const Duration(seconds: 20)}, settle: false);

    await tester.pump(const Duration(seconds: 1));
    expect(find.byKey(const Key('waking-up')), findsNothing);

    await tester.pump(const Duration(seconds: 1));
    expect(find.byKey(const Key('waking-up')), findsOneWidget);
    expect(find.byType(DashboardScreen), findsNothing);

    await tester.pump(const Duration(seconds: 20));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('waking-up')), findsNothing);
    expect(find.byType(DashboardScreen), findsOneWidget);
  });

  testWidgets('offers a retry when the server cannot be reached', (tester) async {
    final backend = await pumpApp(tester, failing: {health}, settle: false);
    await tester.pump(const Duration(seconds: 5));
    await tester.pump();

    expect(find.text('Request failed (503).'), findsOneWidget);
    expect(find.byType(DashboardScreen), findsNothing);

    backend.failing.clear();
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.byType(DashboardScreen), findsOneWidget);
  });

  testWidgets('labels simulated prices clearly', (tester) async {
    await pumpApp(
      tester,
      overrides: {
        health: {...fixture('health'), 'demo_data': true},
      },
    );

    expect(find.byKey(const Key('demo-banner')), findsOneWidget);
    await tester.scrollUntilVisible(find.textContaining('Simulated prices'), 300);
    expect(find.textContaining('Finnhub'), findsNothing);
  });

  testWidgets('real prices have no demo label', (tester) async {
    await pumpApp(tester);

    expect(find.byKey(const Key('demo-banner')), findsNothing);
  });

  testWidgets('the waking-up message fits on a phone at 2x text size', (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await pumpApp(
      tester,
      size: const Size(360, 640),
      delays: {health: const Duration(seconds: 5)},
      settle: false,
    );

    await tester.pump(const Duration(seconds: 2));
    expect(find.byKey(const Key('waking-up')), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();
  });
}
