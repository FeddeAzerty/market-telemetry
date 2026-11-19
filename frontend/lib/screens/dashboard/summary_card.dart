import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/formatters.dart';
import '../../models/market.dart';
import '../../providers/providers.dart';
import '../../theme/app_theme.dart';
import '../../widgets/async_value_view.dart';
import '../../widgets/breadth_bar.dart';
import '../../widgets/change_badge.dart';

class SummaryCard extends ConsumerWidget {
  const SummaryCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final summary = ref.watch(marketSummaryProvider);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: AsyncValueView(
          value: summary,
          keepPreviousOnReload: true,
          onRetry: () => ref.invalidate(marketSummaryProvider),
          loading: const SizedBox(height: 120, child: Center(child: CircularProgressIndicator())),
          data: (s) => Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _SummaryContent(summary: s),
              if (ref.watch(breadthProvider).value case final MarketBreadth b when b.total > 0) ...[
                const SizedBox(height: 16),
                BreadthBar(breadth: b),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _SummaryContent extends StatelessWidget {
  const _SummaryContent({required this.summary});

  final MarketSummary summary;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final quote = summary.quote;
    final muted = theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text('S&P 500', style: theme.textTheme.titleLarge),
            if (summary.isProxy)
              Tooltip(
                message:
                    'The S&P 500 index itself needs a paid data plan, so this shows '
                    'the SPY ETF, which tracks the index closely.',
                child: Chip(
                  key: const Key('proxy-label'),
                  avatar: const Icon(Icons.info_outline, size: 16),
                  label: Text(summary.proxyLabel ?? 'Proxy: ${summary.symbol}'),
                  visualDensity: VisualDensity.compact,
                ),
              ),
          ],
        ),
        const SizedBox(height: 16),
        if (quote == null)
          Text('No price yet. Data appears after the first refresh.', style: muted)
        else ...[
          Wrap(
            spacing: 16,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                formatPrice(quote.price),
                key: const Key('summary-price'),
                style: theme.textTheme.displaySmall?.copyWith(
                  fontWeight: FontWeight.w600,
                  fontFeatures: tabularFigures,
                ),
              ),
              ChangeBadge(changePct: quote.changePct, change: quote.change, large: true),
            ],
          ),
          const SizedBox(height: 12),
          _MarketStatus(open: summary.marketOpen, asOf: quote.asOf, stale: quote.isStale),
        ],
      ],
    );
  }
}

class _MarketStatus extends StatelessWidget {
  const _MarketStatus({required this.open, required this.asOf, required this.stale});

  final bool open;
  final DateTime asOf;
  final bool stale;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final color = open ? context.marketColors.gain : theme.colorScheme.outline;
    return Row(
      children: [
        Icon(Icons.circle, size: 10, color: color),
        const SizedBox(width: 6),
        Flexible(
          child: Text(
            '${open ? 'Market open' : 'Market closed'} · as of ${formatAsOf(asOf)}'
            '${stale ? ' · not from the latest session' : ''}',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
        ),
      ],
    );
  }
}
