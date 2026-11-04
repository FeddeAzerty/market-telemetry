import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:market_telemetry/providers/providers.dart';
import 'package:market_telemetry/router.dart';

import 'helpers.dart';

GoRouter routerOf(WidgetTester tester) =>
    ProviderScope.containerOf(tester.element(find.byType(Navigator).first)).read(routerProvider);

Future<void> goTo(WidgetTester tester, String location) async {
  routerOf(tester).go(location);
  await tester.pumpAndSettle();
}

void main() {
  group('dashboard', () {
    testWidgets('shows the S&P 500 proxy, chart and movers', (tester) async {
      final backend = await pumpApp(tester);

      expect(find.text('S&P 500'), findsOneWidget);
      expect(find.byKey(const Key('proxy-label')), findsOneWidget);
      expect(find.textContaining('SPY ETF'), findsOneWidget);
      expect(find.byKey(const Key('summary-price')), findsOneWidget);
      expect(find.byType(LineChart), findsOneWidget);
      expect(find.text('Top movers today'), findsOneWidget);
      expect(backend.requestsTo('/market/chart').single.queryParameters['range'], '1D');
    });

    testWidgets('ends with the not-financial-advice disclaimer', (tester) async {
      await pumpApp(tester);

      await tester.scrollUntilVisible(find.textContaining('Not financial advice'), 300);

      expect(find.textContaining('Not financial advice'), findsOneWidget);
    });

    testWidgets('switching range requests the new chart', (tester) async {
      final backend = await pumpApp(tester);

      await tester.tap(find.text('1Y'));
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/market/chart').last.queryParameters['range'], '1Y');
    });

    testWidgets('tapping a mover opens its company page', (tester) async {
      await pumpApp(tester);
      final mover = find.byWidgetPredicate(
        (w) => w.key is ValueKey<String> && (w.key! as ValueKey<String>).value.startsWith('mover-'),
      );

      final key = tester.widget(mover.first).key! as ValueKey<String>;
      await tester.tap(mover.first);
      await tester.pumpAndSettle();

      expect(routerOf(tester).state.uri.path, Routes.company(key.value.substring('mover-'.length)));
    });

    testWidgets('refreshes itself while the market is open', (tester) async {
      final backend = await pumpApp(tester);
      final before = backend.requestsTo('/market/summary').length;

      await tester.pump(openMarketRefresh + const Duration(seconds: 1));
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/market/summary').length, before + 1);
      expect(backend.requestsTo('/market/movers').length, greaterThanOrEqualTo(2));
    });
  });

  group('companies', () {
    testWidgets('wide screens show a sortable table', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, Routes.companies);

      expect(find.byKey(const Key('company-table')), findsOneWidget);
      await tester.tap(find.text('Change'));
      await tester.pumpAndSettle();

      final query = backend.requestsTo('/companies').last.queryParameters;
      expect((query['sort'], query['order']), ('change_pct', 'desc'));
    });

    testWidgets('phones show a list instead of a table', (tester) async {
      await pumpApp(tester, size: const Size(400, 800));
      await goTo(tester, Routes.companies);

      expect(find.byKey(const Key('company-list')), findsOneWidget);
      expect(find.byKey(const Key('company-table')), findsNothing);
    });

    testWidgets('search waits for typing to pause before calling the API', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, Routes.companies);
      final before = backend.requestsTo('/companies').length;

      await tester.enterText(find.byKey(const Key('company-search')), 'app');
      await tester.pump(const Duration(milliseconds: 100));
      await tester.enterText(find.byKey(const Key('company-search')), 'apple');
      await tester.pump(const Duration(milliseconds: 100));
      expect(backend.requestsTo('/companies').length, before);

      await tester.pump(const Duration(milliseconds: 300));
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/companies').length, before + 1);
      expect(backend.requestsTo('/companies').last.queryParameters['search'], 'apple');
    });

    testWidgets('sector chips filter the list', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, Routes.companies);

      final energy = find.widgetWithText(ChoiceChip, 'Energy');
      await tester.dragUntilVisible(
        energy,
        find.byKey(const Key('sector-chips')),
        const Offset(-200, 0),
      );
      await tester.ensureVisible(energy);
      await tester.pumpAndSettle();
      await tester.tap(energy);
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/companies').last.queryParameters['sector'], 'Energy');
    });

    testWidgets('rows open the company page', (tester) async {
      await pumpApp(tester);
      await goTo(tester, Routes.companies);

      await tester.tap(find.text('Apple Inc.'));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('company-name')), findsOneWidget);
    });
  });

  group('company detail', () {
    testWidgets('shows price, stats and chart', (tester) async {
      await pumpApp(tester);
      await goTo(tester, Routes.company('AAPL'));

      expect(find.text('Apple Inc.'), findsOneWidget);
      expect(find.text(r'$353.02'), findsOneWidget);
      expect(find.text('Previous close'), findsOneWidget);
      expect(find.byKey(const Key('stale-banner')), findsNothing);
    });

    testWidgets('warns when the price is stale', (tester) async {
      await pumpApp(tester);
      await goTo(tester, Routes.company('KVUE'));

      expect(find.byKey(const Key('stale-banner')), findsOneWidget);
      expect(find.text('No price data for today yet.'), findsOneWidget);
    });

    testWidgets('deep links are case-insensitive', (tester) async {
      await pumpApp(tester);
      await goTo(tester, '/companies/aapl');

      expect(find.byKey(const Key('company-name')), findsOneWidget);
    });

    testWidgets('unknown symbols offer a way back without retrying', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, '/companies/NOPE');

      expect(find.text('Unknown symbol: NOPE'), findsOneWidget);
      expect(backend.requestsTo('/companies/NOPE'), hasLength(1));

      await tester.tap(find.text('Back to companies'));
      await tester.pumpAndSettle();
      expect(routerOf(tester).state.uri.path, Routes.companies);
    });
  });

  group('accessibility', () {
    for (final (name, size) in [
      ('desktop', const Size(1280, 900)),
      ('phone', const Size(400, 800)),
    ]) {
      testWidgets('every screen lays out at 2x text size on $name', (tester) async {
        tester.platformDispatcher.textScaleFactorTestValue = 2;
        addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
        await pumpApp(tester, size: size);

        for (final location in [Routes.dashboard, Routes.companies, Routes.company('AAPL')]) {
          await goTo(tester, location);
          expect(tester.takeException(), isNull, reason: location);
        }
      });
    }
  });

  group('shell', () {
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

    testWidgets('unknown pages show a not-found screen', (tester) async {
      await pumpApp(tester);
      await goTo(tester, '/does/not/exist');

      expect(find.text('Page not found'), findsOneWidget);
    });
  });
}
