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
  bool _compare = false;

  bool get _canCompare => widget.symbol != null;

  ChartRequest get _request =>
      (symbol: widget.symbol, range: _range, compare: _canCompare && _compare);

  String _intervalNote(PriceChart chart) => switch (chart.interval) {
    '5min' => '5-minute bars',
    'sampled' => 'Sampled about every 10 minutes',
    _ => 'Daily closes',
  };

  @override
  Widget build(BuildContext context) {
    final chart = ref.watch(chartProvider(_request));
    final theme = Theme.of(context);
    final note = theme.textTheme.labelSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);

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
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    if (_canCompare)
                      FilterChip(
                        key: const Key('compare-toggle'),
                        label: const Text('vs $benchmarkLabel'),
                        tooltip: 'Compare with the S&P 500 (SPY) in % change',
                        selected: _compare,
                        onSelected: (on) => setState(() => _compare = on),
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
                  Wrap(
                    spacing: 16,
                    runSpacing: 4,
                    children: [
                      Text(_intervalNote(c), style: note),
                      if (c.hasBenchmark)
                        Text(
                          '— ${c.symbol}   - - $benchmarkLabel (SPY), % change',
                          key: const Key('compare-legend'),
                          style: note,
                        ),
                    ],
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
