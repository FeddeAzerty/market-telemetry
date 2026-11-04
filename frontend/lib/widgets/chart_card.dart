import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/chart.dart';
import '../providers/providers.dart';
import 'async_value_view.dart';
import 'change_badge.dart';
import 'price_chart.dart';

class ChartCard extends ConsumerStatefulWidget {
  const ChartCard({super.key, this.symbol, this.title = 'Price'});

  final String? symbol;
  final String title;

  @override
  ConsumerState<ChartCard> createState() => _ChartCardState();
}

class _ChartCardState extends ConsumerState<ChartCard> {
  ChartRange _range = ChartRange.day;

  ChartRequest get _request => (symbol: widget.symbol, range: _range);

  String _intervalNote(PriceChart chart) => switch (chart.interval) {
    '5min' => '5-minute bars',
    'sampled' => 'Sampled about every 10 minutes',
    _ => 'Daily closes',
  };

  @override
  Widget build(BuildContext context) {
    final chart = ref.watch(chartProvider(_request));
    final theme = Theme.of(context);

    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              runSpacing: 8,
              children: [
                Wrap(
                  spacing: 12,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(widget.title, style: theme.textTheme.titleMedium),
                    if (chart.value case final PriceChart c when c.changePct != null)
                      ChangeBadge(changePct: c.changePct),
                  ],
                ),
                SegmentedButton<ChartRange>(
                  showSelectedIcon: false,
                  style: const ButtonStyle(visualDensity: VisualDensity.compact),
                  segments: [
                    for (final r in ChartRange.values)
                      ButtonSegment(value: r, label: Text(r.code), tooltip: _tooltip(r)),
                  ],
                  selected: {_range},
                  onSelectionChanged: (s) => setState(() => _range = s.first),
                ),
              ],
            ),
            const SizedBox(height: 16),
            AsyncValueView(
              value: chart,
              keepPreviousOnReload: true,
              onRetry: () => ref.invalidate(chartProvider(_request)),
              loading: const SizedBox(
                height: 260,
                child: Center(child: CircularProgressIndicator()),
              ),
              data: (c) => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  PriceChartView(chart: c),
                  const SizedBox(height: 8),
                  Text(
                    _intervalNote(c),
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  String _tooltip(ChartRange range) => switch (range) {
    ChartRange.day => 'Today',
    ChartRange.month => 'Past month',
    ChartRange.year => 'Past year',
  };
}
