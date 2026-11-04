import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:market_telemetry/router.dart';

import 'helpers.dart';

GoRouter routerOf(WidgetTester tester) =>
    ProviderScope.containerOf(tester.element(find.byType(Navigator).first)).read(routerProvider);

void main() {
  testWidgets('dashboard loads the S&P 500 proxy from the API', (tester) async {
    final backend = await pumpApp(tester);

    expect(find.byKey(const Key('summary-text')), findsOneWidget);
    expect(find.textContaining('SPY ETF'), findsOneWidget);
    expect(backend.requests.map((u) => u.path), contains('/api/v1/market/summary'));
  });

  testWidgets('wide screens use a navigation rail', (tester) async {
    await pumpApp(tester);

    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
  });

  testWidgets('phones use a bottom navigation bar', (tester) async {
    await pumpApp(tester, size: const Size(400, 800));

    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.byType(NavigationRail), findsNothing);
  });

  testWidgets('navigates from the company list to a company page', (tester) async {
    await pumpApp(tester);

    await tester.tap(find.text('Companies').first);
    await tester.pumpAndSettle();
    expect(find.text('S&P 500 Companies'), findsOneWidget);

    routerOf(tester).go(Routes.company('AAPL'));
    await tester.pumpAndSettle();
    expect(find.text('Apple Inc.: \$353.02'), findsOneWidget);
  });

  testWidgets('deep links are case-insensitive', (tester) async {
    await pumpApp(tester);

    routerOf(tester).go('/companies/aapl');
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('detail-text')), findsOneWidget);
  });

  testWidgets('unknown symbols show the API error without retrying', (tester) async {
    final backend = await pumpApp(tester);

    routerOf(tester).go('/companies/NOPE');
    await tester.pumpAndSettle();

    expect(find.text('Unknown symbol: NOPE'), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
    expect(backend.requests.where((u) => u.path.endsWith('/NOPE')), hasLength(1));
  });

  testWidgets('unknown pages show a not-found screen', (tester) async {
    await pumpApp(tester);

    routerOf(tester).go('/does/not/exist');
    await tester.pumpAndSettle();

    expect(find.text('Page not found'), findsOneWidget);
  });
}
