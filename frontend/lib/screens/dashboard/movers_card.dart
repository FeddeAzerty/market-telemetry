import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../models/market.dart';
import '../../providers/providers.dart';
import '../../router.dart';
import '../../theme/app_theme.dart';
import '../../widgets/async_value_view.dart';
import '../../widgets/change_badge.dart';

class MoversCard extends ConsumerWidget {
  const MoversCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final movers = ref.watch(moversProvider);
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text('Top movers today', style: theme.textTheme.titleMedium),
            ),
            AsyncValueView(
              value: movers,
              keepPreviousOnReload: true,
              onRetry: () => ref.invalidate(moversProvider),
              loading: const SizedBox(
                height: 200,
                child: Center(child: CircularProgressIndicator()),
              ),
              data: (m) => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _MoverSection(title: 'Gainers', icon: Icons.trending_up, movers: m.gainers),
                  const Divider(height: 24),
                  _MoverSection(title: 'Losers', icon: Icons.trending_down, movers: m.losers),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MoverSection extends StatelessWidget {
  const _MoverSection({required this.title, required this.icon, required this.movers});

  final String title;
  final IconData icon;
  final List<Mover> movers;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Row(
            children: [
              Icon(icon, size: 18, color: theme.colorScheme.onSurfaceVariant),
              const SizedBox(width: 6),
              Text(title, style: theme.textTheme.labelLarge),
            ],
          ),
        ),
        if (movers.isEmpty)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Text(
              'None yet today.',
              style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          )
        else
          for (final mover in movers) _MoverTile(mover: mover),
      ],
    );
  }
}

class _MoverTile extends StatelessWidget {
  const _MoverTile({required this.mover});

  final Mover mover;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListTile(
      key: Key('mover-${mover.symbol}'),
      dense: true,
      onTap: () => context.go(Routes.company(mover.symbol)),
      title: Text(mover.symbol, style: theme.textTheme.titleSmall),
      subtitle: Text(mover.name, maxLines: 1, overflow: TextOverflow.ellipsis),
      trailing: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Text(
            formatPrice(mover.price),
            style: theme.textTheme.bodyMedium?.copyWith(fontFeatures: tabularFigures),
          ),
          const SizedBox(height: 2),
          ChangeBadge(changePct: mover.changePct),
        ],
      ),
    );
  }
}
