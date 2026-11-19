import 'package:flutter/material.dart';

import '../models/market.dart';
import '../theme/app_theme.dart';

class BreadthBar extends StatelessWidget {
  const BreadthBar({super.key, required this.breadth});

  final MarketBreadth breadth;

  @override
  Widget build(BuildContext context) {
    if (breadth.total == 0) return const SizedBox.shrink();
    final colors = context.marketColors;
    final theme = Theme.of(context);
    final segments = [
      ('advancers', breadth.advancers, colors.gain),
      ('unchanged', breadth.unchanged, colors.neutral),
      ('decliners', breadth.decliners, colors.loss),
    ];
    final summary =
        '${breadth.advancers} up · ${breadth.decliners} down · ${breadth.unchanged} flat';

    return Semantics(
      label: 'Market breadth: $summary',
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: SizedBox(
              height: 8,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final (name, count, color) in segments)
                    if (count > 0)
                      Expanded(
                        key: Key('breadth-$name'),
                        flex: count,
                        child: ColoredBox(color: color),
                      ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 6),
          Text(
            summary,
            key: const Key('breadth-summary'),
            style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}
