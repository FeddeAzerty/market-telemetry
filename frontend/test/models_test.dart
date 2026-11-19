import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/models/chart.dart';
import 'package:market_telemetry/models/company.dart';
import 'package:market_telemetry/models/market.dart';

import 'helpers.dart';

void main() {
  test('parses market summary from the live API shape', () {
    final summary = MarketSummary.fromJson(fixture('market_summary'));

    expect(summary.symbol, 'SPY');
    expect(summary.isProxy, isTrue);
    expect(summary.proxyLabel, contains('S&P 500'));
    expect(summary.quote!.price, greaterThan(0));
    expect(summary.quote!.asOf.isUtc, isTrue);
  });

  test('parses charts and keeps points in order', () {
    final chart = PriceChart.fromJson(fixture('spy_chart_1d'));

    expect(chart.range, ChartRange.day);
    expect(chart.interval, '5min');
    expect(chart.points, isNotEmpty);
    for (var i = 1; i < chart.points.length; i++) {
      expect(chart.points[i].ts.isAfter(chart.points[i - 1].ts), isTrue);
    }
  });

  test('parses daily company chart', () {
    final chart = PriceChart.fromJson(fixture('aapl_chart_1m'));

    expect((chart.symbol, chart.range, chart.interval), ('AAPL', ChartRange.month, '1day'));
  });

  test('parses movers with gainers up and losers down', () {
    final movers = Movers.fromJson(fixture('movers'));

    expect(movers.gainers.every((m) => m.changePct > 0), isTrue);
    expect(movers.losers.every((m) => m.changePct < 0), isTrue);
  });

  test('parses a company page and detail', () {
    final page = CompanyPage.fromJson(fixture('companies_page'));
    final detail = CompanyDetail.fromJson(fixture('company_aapl'));

    expect(page.items, hasLength(3));
    expect(page.total, greaterThan(500));
    expect(page.pageCount, (page.total / 3).ceil());
    expect((detail.symbol, detail.name), ('AAPL', 'Apple Inc.'));
    expect(detail.quote!.prevClose, isNotNull);
  });

  test('handles missing quote and nullable numbers', () {
    final detail = CompanyDetail.fromJson({
      'symbol': 'NEW',
      'name': 'Newly Listed',
      'sector': null,
      'sub_industry': null,
      'market_cap': null,
      'website': null,
      'has_logo': false,
      'quote': null,
      'range_52w': null,
      'performance': <Object?>[],
    });
    final row = CompanyRow.fromJson({
      'symbol': 'NEW',
      'name': 'Newly Listed',
      'sector': null,
      'price': null,
      'change_pct': null,
      'market_cap': null,
      'as_of': null,
      'is_stale': true,
      'has_logo': false,
    });

    expect(detail.quote, isNull);
    expect((row.price, row.changePct, row.asOf), (null, null, null));
  });

  test('integer JSON numbers parse as doubles', () {
    final point = ChartPoint.fromJson({'ts': '2026-11-04T14:30:00Z', 'close': 700});

    expect(point.close, 700.0);
  });

  test('companies query builds API parameters', () {
    const query = CompaniesQuery(search: '  apple ', sector: 'Energy', sort: CompanySort.changePct);

    expect(query.toQueryParameters(), {
      'search': 'apple',
      'sector': 'Energy',
      'sort': 'change_pct',
      'order': 'asc',
      'page': 1,
      'page_size': 50,
    });
  });
}
