import 'package:flutter/material.dart';

import '../core/formatters.dart';
import '../models/company.dart';
import '../theme/app_theme.dart';

class RangeBar extends StatelessWidget {
  const RangeBar({super.key, required this.label, required this.range, required this.price});

  final String label;
  final PriceRange range;
  final double price;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final position = range.positionOf(price);
    final numbers = theme.textTheme.bodySmall?.copyWith(fontFeatures: tabularFigures);
    return Semantics(
      label:
          '$label from ${formatPrice(range.low)} to ${formatPrice(range.high)}, '
          'currently ${formatPrice(price)}',
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: theme.textTheme.labelMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
          const SizedBox(height: 8),
          LayoutBuilder(
            builder: (context, constraints) {
              const marker = 14.0;
              final left = (constraints.maxWidth - marker) * position;
              return SizedBox(
                height: marker,
                child: Stack(
                  alignment: Alignment.centerLeft,
                  children: [
                    Container(
                      height: 6,
                      decoration: BoxDecoration(
                        color: theme.colorScheme.surfaceContainerHighest,
                        borderRadius: BorderRadius.circular(3),
                      ),
                    ),
                    Positioned(
                      left: left,
                      child: Container(
                        key: const Key('range-marker'),
                        width: marker,
                        height: marker,
                        decoration: BoxDecoration(
                          color: theme.colorScheme.primary,
                          shape: BoxShape.circle,
                          border: Border.all(color: theme.colorScheme.surface, width: 2),
                        ),
                      ),
                    ),
                  ],
                ),
              );
            },
          ),
          const SizedBox(height: 6),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Flexible(child: Text(formatPrice(range.low), style: numbers)),
              const SizedBox(width: 8),
              Flexible(
                child: Text(formatPrice(range.high), style: numbers, textAlign: TextAlign.end),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
