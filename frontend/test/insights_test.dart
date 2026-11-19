import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/core/formatters.dart';
import 'package:market_telemetry/models/chart.dart';
import 'package:market_telemetry/models/company.dart';
import 'package:market_telemetry/models/market.dart';
import 'package:market_telemetry/widgets/heatmap.dart';
import 'package:market_telemetry/widgets/price_chart.dart';

import 'helpers.dart';

void main() {
  group('models', () {
    test('parse breadth from the live API shape', () {
      final breadth = MarketBreadth.fromJson(fixture('breadth'));

      expect(breadth.total, breadth.advancers + breadth.decliners + breadth.unchanged);
      expect(breadth.total, greaterThan(400));
    });

    test('parse the heatmap with sectors ordered by size', () {
      final heatmap = Heatmap.fromJson(fixture('heatmap'));

      expect(heatmap.sectors, isNotEmpty);
      for (var i = 1; i < heatmap.sectors.length; i++) {
        expect(
          heatmap.sectors[i - 1].marketCap,
          greaterThanOrEqualTo(heatmap.sectors[i].marketCap),
        );
      }
      expect(heatmap.sectors.first.companies.first.marketCap, greaterThan(0));
    });

    test('parse company profile, range and performance', () {
      final detail = CompanyDetail.fromJson(fixture('company_aapl'));

      expect(detail.marketCap, greaterThan(1e12));
      expect(detail.hasLogo, isTrue);
      expect(detail.website, startsWith('https://'));
      expect(detail.range52w!.low, lessThan(detail.range52w!.high));
      expect(detail.performance.map((p) => p.period), ['1W', '1M', 'YTD', '1Y']);
    });

    test('parse the benchmark series for comparisons', () {
      final chart = PriceChart.fromJson(fixture('aapl_chart_1m_compare'));
      final plain = PriceChart.fromJson(fixture('aapl_chart_1m'));

      expect(chart.benchmarkSymbol, 'SPY');
      expect(chart.benchmark, hasLength(chart.points.length));
      expect(chart.hasBenchmark, isTrue);
      expect(plain.hasBenchmark, isFalse);
    });

    test('range position is clamped between the low and the high', () {
      const range = PriceRange(low: 100, high: 200);

      expect(range.positionOf(150), 0.5);
      expect(range.positionOf(90), 0);
      expect(range.positionOf(250), 1);
      expect(const PriceRange(low: 5, high: 5).positionOf(5), 0.5);
    });
  });

  test('percent change starts from the first available value', () {
    final changes = asPercentChange([null, 100, 110, null, 90]);
    expect([changes[0], changes[3]], [null, null]);
    expect(changes[1], closeTo(0, 1e-9));
    expect(changes[2], closeTo(10, 1e-9));
    expect(changes[4], closeTo(-10, 1e-9));
    expect(asPercentChange(<double>[50, 55]), [0, closeTo(10, 1e-9)]);
    expect(asPercentChange([null, null]), [null, null]);
  });

  test('market caps are shown in compact form', () {
    expect(formatMarketCap(5121867472538.6), r'$5.12T');
    expect(formatMarketCap(845300000000), r'$845B');
    expect(formatMarketCap(null), '—');
  });

  group('heat colours', () {
    test('no change is neutral grey', () {
      expect(heatColor(0), const Color(0xFF3F4652));
    });

    test('gains are green and losses red, saturating at three percent', () {
      final gain = heatColor(3);
      final loss = heatColor(-3);

      expect(gain.g, greaterThan(gain.r));
      expect(loss.r, greaterThan(loss.g));
      expect(heatColor(10), gain);
      expect(heatColor(-10), loss);
    });
  });
}
