import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:market_telemetry/providers/providers.dart';
import 'package:market_telemetry/core/formatters.dart';
import 'package:market_telemetry/models/json.dart';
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

    testWidgets('refreshes every minute while the market is open', (tester) async {
      final backend = await pumpApp(
        tester,
        overrides: {'/api/v1/market/summary': marketSummaryWith(open: true)},
      );
      final before = backend.requestsTo('/market/summary').length;

      await tester.pump(openMarketRefresh + const Duration(seconds: 1));
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/market/summary').length, before + 1);
      expect(backend.requestsTo('/market/movers').length, greaterThanOrEqualTo(2));
    });
  });

  group('market insights', () {
    testWidgets('refreshes only every 10 minutes while the market is closed', (tester) async {
      final backend = await pumpApp(
        tester,
        overrides: {'/api/v1/market/summary': marketSummaryWith(open: false)},
      );
      final before = backend.requestsTo('/market/summary').length;

      await tester.pump(openMarketRefresh + const Duration(seconds: 1));
      await tester.pumpAndSettle();
      expect(backend.requestsTo('/market/summary').length, before);

      await tester.pump(closedMarketRefresh);
      await tester.pumpAndSettle();
      expect(backend.requestsTo('/market/summary').length, before + 1);
    });

    testWidgets('summary shows how many stocks are up and down', (tester) async {
      await pumpApp(tester);
      final breadth = fixture('breadth');

      expect(
        find.text(
          '${breadth['advancers']} up · ${breadth['decliners']} down · ${breadth['unchanged']} flat',
        ),
        findsOneWidget,
      );
      final up = tester.getSize(find.byKey(const Key('breadth-advancers')));
      final down = tester.getSize(find.byKey(const Key('breadth-decliners')));
      expect((up.height, down.height), (8, 8));
      expect(
        up.width / down.width,
        closeTo((breadth['advancers']! as int) / (breadth['decliners']! as int), 0.05),
      );
    });

    testWidgets('heatmap tiles open their company', (tester) async {
      await pumpApp(tester);
      final sectors = fixture('heatmap')['sectors']! as List<Object?>;
      final first = ((sectors.first! as Json)['companies']! as List<Object?>).first! as Json;
      final tile = find.byKey(Key('heat-${first['symbol']}'));

      await tester.scrollUntilVisible(tile, 300);
      await tester.ensureVisible(tile);
      await tester.pumpAndSettle();
      await tester.tap(tile);
      await tester.pumpAndSettle();

      expect(routerOf(tester).state.uri.path, Routes.company(first['symbol']! as String));
    });

    testWidgets('heatmap explains when company sizes are still loading', (tester) async {
      await pumpApp(
        tester,
        overrides: {
          '/api/v1/market/heatmap': {'as_of': null, 'sectors': <Object?>[]},
        },
      );
      final message = find.textContaining('Company sizes are still loading');

      await tester.scrollUntilVisible(message, 300);

      expect(message, findsOneWidget);
    });
  });

  group('companies', () {
    testWidgets('wide screens show a sortable table', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, Routes.companies);

      expect(find.byKey(const Key('company-table')), findsOneWidget);
      await tester.ensureVisible(find.text('Change'));
      await tester.pumpAndSettle();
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
      final price = (fixture('company_aapl')['quote']! as Json)['price']! as num;
      expect(find.text(formatPrice(price.toDouble())), findsOneWidget);
      expect(find.text('Previous close'), findsOneWidget);
      expect(find.byKey(const Key('stale-banner')), findsNothing);
    });

    testWidgets('shows profile, performance and the 52-week range', (tester) async {
      await pumpApp(tester);
      await goTo(tester, Routes.company('AAPL'));
      final detail = fixture('company_aapl');

      expect(find.byKey(const Key('market-cap')), findsOneWidget);
      expect(find.byKey(const Key('website-link')), findsOneWidget);
      for (final period in ['1W', '1M', 'YTD', '1Y']) {
        expect(find.byKey(Key('period-$period')), findsOneWidget);
      }
      expect(find.byKey(const Key('range-marker')), findsOneWidget);
      expect(detail['has_logo'], isTrue);
    });

    testWidgets('comparing with the S&P 500 requests the benchmark series', (tester) async {
      final backend = await pumpApp(tester);
      await goTo(tester, Routes.company('AAPL'));

      await tester.tap(find.byKey(const Key('compare-toggle')));
      await tester.pumpAndSettle();

      expect(backend.requestsTo('/companies/AAPL/chart').last.queryParameters['compare'], 'true');
      expect(find.byKey(const Key('compare-legend')), findsOneWidget);
    });

    testWidgets('companies without a logo show their initial instead', (tester) async {
      await pumpApp(tester);
      await goTo(tester, Routes.company('KVUE'));

      expect(find.byKey(const Key('logo-fallback-KVUE')), findsOneWidget);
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
