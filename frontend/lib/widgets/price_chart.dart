import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../core/formatters.dart';
import '../models/chart.dart';
import '../theme/app_theme.dart';

class PriceChartView extends StatelessWidget {
  const PriceChartView({super.key, required this.chart, this.height = 260});

  final PriceChart chart;
  final double height;

  String _label(DateTime ts) => switch (chart.range) {
    ChartRange.day => formatTime(ts),
    ChartRange.month => formatDay(ts),
    ChartRange.year => formatMonth(ts),
  };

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

    final reference = chart.baseline ?? points.first.close;
    final color = context.marketColors.forChange(points.last.close - reference);
    final closes = points.map((p) => p.close);
    final low = math.min(closes.reduce(math.min), reference);
    final high = math.max(closes.reduce(math.max), reference);
    final padding = math.max((high - low) * 0.08, high * 0.001);
    final labelEvery = math.max(1, (points.length / 4).ceil());

    return SizedBox(
      height: height,
      child: Semantics(
        label:
            '${chart.symbol} ${chart.range.code} price chart, from '
            '${formatPrice(points.first.close)} to ${formatPrice(points.last.close)}',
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
                if (chart.baseline != null)
                  HorizontalLine(
                    y: chart.baseline!,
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
                            formatCompactPrice(value),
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
                getTooltipItems: (spots) => [
                  for (final spot in spots)
                    LineTooltipItem(
                      '${formatPrice(spot.y)}\n',
                      theme.textTheme.labelLarge!.copyWith(
                        color: theme.colorScheme.onInverseSurface,
                        fontFeatures: tabularFigures,
                      ),
                      children: [
                        TextSpan(
                          text: chart.range.isIntraday
                              ? formatAsOf(points[spot.x.round()].ts)
                              : formatDay(points[spot.x.round()].ts),
                          style: theme.textTheme.labelSmall!.copyWith(
                            color: theme.colorScheme.onInverseSurface,
                          ),
                        ),
                      ],
                    ),
                ],
              ),
            ),
            lineBarsData: [
              LineChartBarData(
                spots: [
                  for (var i = 0; i < points.length; i++) FlSpot(i.toDouble(), points[i].close),
                ],
                color: color,
                barWidth: 2,
                isStrokeCapRound: true,
                dotData: const FlDotData(show: false),
                belowBarData: BarAreaData(
                  show: true,
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [color.withValues(alpha: 0.25), color.withValues(alpha: 0)],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
