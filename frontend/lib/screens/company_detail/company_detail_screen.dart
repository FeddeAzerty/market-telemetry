import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api_client.dart';
import '../../core/formatters.dart';
import '../../models/company.dart';
import '../../models/market.dart';
import '../../providers/providers.dart';
import '../../router.dart';
import '../../theme/app_theme.dart';
import '../../widgets/async_value_view.dart';
import '../../widgets/change_badge.dart';
import '../../widgets/chart_card.dart';
import '../../widgets/company_logo.dart';
import '../../widgets/disclaimer.dart';
import '../../widgets/range_bar.dart';

class CompanyDetailScreen extends ConsumerWidget {
  const CompanyDetailScreen({super.key, required this.symbol});

  final String symbol;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final detail = ref.watch(companyDetailProvider(symbol));
    final notFound = detail.error is ApiException && (detail.error! as ApiException).isNotFound;

    return Scaffold(
      appBar: AppBar(title: Text(symbol)),
      body: AsyncValueView(
        value: detail,
        keepPreviousOnReload: true,
        onRetry: () => ref.invalidate(companyDetailProvider(symbol)),
        errorAction: notFound
            ? FilledButton.tonal(
                onPressed: () => context.go(Routes.companies),
                child: const Text('Back to companies'),
              )
            : null,
        data: (d) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1000),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _Header(detail: d),
                    const SizedBox(height: 16),
                    ChartCard(symbol: d.symbol),
                    if (_Insights.hasContent(d)) ...[
                      const SizedBox(height: 16),
                      _Insights(detail: d),
                    ],
                    if (d.quote != null) ...[const SizedBox(height: 16), _Stats(quote: d.quote!)],
                    const Disclaimer(),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

Uri? _websiteUri(String? website) {
  final uri = website == null ? null : Uri.tryParse(website);
  return uri != null && (uri.scheme == 'https' || uri.scheme == 'http') && uri.host.isNotEmpty
      ? uri
      : null;
}

class _Header extends StatelessWidget {
  const _Header({required this.detail});

  final CompanyDetail detail;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final quote = detail.quote;
    final muted = theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CompanyLogo(symbol: detail.symbol, hasLogo: detail.hasLogo, size: 52),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        detail.name,
                        key: const Key('company-name'),
                        style: theme.textTheme.headlineSmall,
                      ),
                      if (_websiteUri(detail.website) case final Uri site)
                        TextButton.icon(
                          key: const Key('website-link'),
                          style: TextButton.styleFrom(
                            padding: EdgeInsets.zero,
                            visualDensity: VisualDensity.compact,
                          ),
                          onPressed: () => launchUrl(site, mode: LaunchMode.externalApplication),
                          icon: const Icon(Icons.open_in_new, size: 16),
                          label: Text(site.host),
                        ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                Chip(label: Text(detail.symbol), visualDensity: VisualDensity.compact),
                if (detail.sector != null)
                  Chip(label: Text(detail.sector!), visualDensity: VisualDensity.compact),
                if (detail.subIndustry != null)
                  Chip(label: Text(detail.subIndustry!), visualDensity: VisualDensity.compact),
                if (detail.marketCap != null)
                  Chip(
                    key: const Key('market-cap'),
                    avatar: const Icon(Icons.account_balance_outlined, size: 16),
                    label: Text('Market cap ${formatMarketCap(detail.marketCap)}'),
                    visualDensity: VisualDensity.compact,
                  ),
              ],
            ),
            const SizedBox(height: 16),
            if (quote == null)
              Text('No price yet. Data appears after the next refresh.', style: muted)
            else ...[
              Wrap(
                spacing: 16,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  Text(
                    formatPrice(quote.price),
                    key: const Key('company-price'),
                    style: theme.textTheme.displaySmall?.copyWith(
                      fontWeight: FontWeight.w600,
                      fontFeatures: tabularFigures,
                    ),
                  ),
                  ChangeBadge(changePct: quote.changePct, change: quote.change, large: true),
                ],
              ),
              const SizedBox(height: 8),
              Text('As of ${formatAsOf(quote.asOf)}', style: muted),
              if (quote.isStale) ...[const SizedBox(height: 12), _StaleBanner(asOf: quote.asOf)],
            ],
          ],
        ),
      ),
    );
  }
}

class _StaleBanner extends StatelessWidget {
  const _StaleBanner({required this.asOf});

  final DateTime asOf;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      key: const Key('stale-banner'),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.tertiaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          Icon(Icons.schedule, color: scheme.onTertiaryContainer),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              'This price is from ${formatAsOf(asOf)}, not the latest trading session. '
              'The stock may be halted or no longer listed.',
              style: TextStyle(color: scheme.onTertiaryContainer),
            ),
          ),
        ],
      ),
    );
  }
}

class _Stats extends StatelessWidget {
  const _Stats({required this.quote});

  final Quote quote;

  @override
  Widget build(BuildContext context) {
    final stats = [
      ('Open', quote.open),
      ('High', quote.high),
      ('Low', quote.low),
      ('Previous close', quote.prevClose),
    ];
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Wrap(
          spacing: 32,
          runSpacing: 16,
          children: [
            for (final (label, value) in stats)
              SizedBox(
                width: 140,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      label,
                      style: theme.textTheme.labelMedium?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      formatPrice(value),
                      style: theme.textTheme.titleMedium?.copyWith(fontFeatures: tabularFigures),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _Insights extends StatelessWidget {
  const _Insights({required this.detail});

  final CompanyDetail detail;

  static bool hasContent(CompanyDetail detail) =>
      detail.performance.any((p) => p.changePct != null) ||
      (detail.range52w != null && detail.quote != null);

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final price = detail.quote?.price;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Performance', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [for (final period in detail.performance) _PeriodTile(change: period)],
            ),
            if (detail.range52w case final PriceRange range when price != null) ...[
              const SizedBox(height: 20),
              RangeBar(label: '52-week range', range: range, price: price),
            ],
          ],
        ),
      ),
    );
  }
}

class _PeriodTile extends StatelessWidget {
  const _PeriodTile({required this.change});

  final PeriodChange change;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      key: Key('period-${change.period}'),
      constraints: const BoxConstraints(minWidth: 96),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        border: Border.all(color: theme.colorScheme.outlineVariant),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            change.period,
            style: theme.textTheme.labelMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
          const SizedBox(height: 6),
          if (change.changePct == null)
            const Text('—')
          else
            ChangeBadge(changePct: change.changePct),
        ],
      ),
    );
  }
}
