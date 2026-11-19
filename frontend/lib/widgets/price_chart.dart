import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../core/formatters.dart';
import '../models/chart.dart';
import '../theme/app_theme.dart';

const benchmarkLabel = 'S&P 500';

List<double?> asPercentChange(List<double?> values) {
  double? base;
  for (final v in values) {
    if (v != null && v != 0) {
      base = v;
      break;
    }
  }
  return [for (final v in values) v == null || base == null ? null : (v / base - 1) * 100];
}

class PriceChartView extends StatelessWidget {
  const PriceChartView({super.key, required this.chart, this.height = 260});

  final PriceChart chart;
  final double height;

  String _label(DateTime ts) => switch (chart.range) {
    ChartRange.day => formatTime(ts),
    ChartRange.month => formatDay(ts),
    ChartRange.year => formatMonth(ts),
  };

  String _when(DateTime ts) => chart.range.isIntraday ? formatAsOf(ts) : formatDay(ts);

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final points = chart.points;

    if (points.length < 2) {
      return SizedBox(
        height: height,
        child: Center(
          child: Text(
            chart.range.isIntraday
                ? 'No price data for today yet.'
                : 'Price history is still loading for this range.',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
        ),
      );
    }

    final compare = chart.hasBenchmark;
    final closes = [for (final p in points) p.close];
    final main = compare ? asPercentChange(closes).cast<double>() : closes;
    final bench = compare ? asPercentChange(chart.benchmark!) : null;
    final reference = compare ? 0.0 : (chart.baseline ?? closes.first);
    final color = context.marketColors.forChange(main.last - reference);

    final values = [...main, ...?bench?.whereType<double>(), reference];
    final low = values.reduce(math.min);
    final high = values.reduce(math.max);
    final padding = math.max((high - low) * 0.08, compare ? 0.1 : high * 0.001);
    final labelEvery = math.max(1, (points.length / 4).ceil());
    final benchValues = bench?.whereType<double>() ?? const <double>[];
    final benchLast = benchValues.isEmpty ? null : benchValues.last;
    final onTooltip = theme.colorScheme.onInverseSurface;

    String axisLabel(double value) =>
        compare ? formatSignedPercent(value) : formatCompactPrice(value);

    String valueLabel(LineBarSpot spot) => compare
        ? '${spot.barIndex == 0 ? chart.symbol : benchmarkLabel} ${formatSignedPercent(spot.y)}'
        : formatPrice(spot.y);

    return SizedBox(
      height: height,
      child: Semantics(
        label: compare
            ? '${chart.symbol} versus $benchmarkLabel over ${chart.range.code}: '
                  '${formatSignedPercent(main.last)} against ${formatSignedPercent(benchLast)}'
            : '${chart.symbol} ${chart.range.code} price chart, from '
                  '${formatPrice(closes.first)} to ${formatPrice(closes.last)}',
        child: LineChart(
          duration: Duration.zero,
          LineChartData(
            minX: 0,
            maxX: (points.length - 1).toDouble(),
            minY: low - padding,
            maxY: high + padding,
            gridData: FlGridData(
              drawVerticalLine: false,
              getDrawingHorizontalLine: (_) => FlLine(
                color: theme.colorScheme.outlineVariant.withValues(alpha: 0.5),
                strokeWidth: 1,
              ),
            ),
            borderData: FlBorderData(show: false),
            extraLinesData: ExtraLinesData(
              horizontalLines: [
                if (compare || chart.baseline != null)
                  HorizontalLine(
                    y: reference,
                    color: theme.colorScheme.outline,
                    strokeWidth: 1,
                    dashArray: const [4, 4],
                  ),
              ],
            ),
            titlesData: FlTitlesData(
              topTitles: const AxisTitles(),
              rightTitles: const AxisTitles(),
              leftTitles: AxisTitles(
                sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 64,
                  getTitlesWidget: (value, meta) => value == meta.min || value == meta.max
                      ? const SizedBox.shrink()
                      : SideTitleWidget(
                          meta: meta,
                          child: Text(
                            axisLabel(value),
                            style: theme.textTheme.labelSmall?.copyWith(
                              fontFeatures: tabularFigures,
                            ),
                          ),
                        ),
                ),
              ),
              bottomTitles: AxisTitles(
                sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 28,
                  interval: labelEvery.toDouble(),
                  getTitlesWidget: (value, meta) {
                    final index = value.round();
                    final offGrid = index % labelEvery != 0;
                    if (index != value || index < 0 || index >= points.length || offGrid) {
                      return const SizedBox.shrink();
                    }
                    return SideTitleWidget(
                      meta: meta,
                      child: Text(_label(points[index].ts), style: theme.textTheme.labelSmall),
                    );
                  },
                ),
              ),
            ),
            lineTouchData: LineTouchData(
              touchTooltipData: LineTouchTooltipData(
                getTooltipColor: (_) => theme.colorScheme.inverseSurface,
                fitInsideHorizontally: true,
                fitInsideVertically: true,
                maxContentWidth: 180,
                getTooltipItems: (spots) => [
                  for (final spot in spots)
                    LineTooltipItem(
                      valueLabel(spot),
                      theme.textTheme.labelLarge!.copyWith(
                        color: onTooltip,
                        fontFeatures: tabularFigures,
                      ),
                      children: [
                        if (spot == spots.last)
                          TextSpan(
                            text: '\n${_when(points[spot.x.round()].ts)}',
                            style: theme.textTheme.labelSmall!.copyWith(color: onTooltip),
                          ),
                      ],
                    ),
                ],
              ),
            ),
            lineBarsData: [
              LineChartBarData(
                spots: [for (var i = 0; i < points.length; i++) FlSpot(i.toDouble(), main[i])],
                color: color,
                barWidth: 2,
                isStrokeCapRound: true,
                dotData: const FlDotData(show: false),
                belowBarData: BarAreaData(
                  show: !compare,
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [color.withValues(alpha: 0.25), color.withValues(alpha: 0)],
                  ),
                ),
              ),
              if (bench != null)
                LineChartBarData(
                  spots: [
                    for (var i = 0; i < bench.length; i++)
                      bench[i] == null ? FlSpot.nullSpot : FlSpot(i.toDouble(), bench[i]!),
                  ],
                  color: theme.colorScheme.outline,
                  barWidth: 1.5,
                  dashArray: const [5, 4],
                  dotData: const FlDotData(show: false),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
