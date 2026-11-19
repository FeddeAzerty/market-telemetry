import 'package:flutter/material.dart';

import '../core/formatters.dart';
import '../theme/app_theme.dart';
import 'change_badge.dart';

class QuoteRow extends StatelessWidget {
  const QuoteRow({
    super.key,
    required this.symbol,
    required this.subtitle,
    required this.price,
    required this.changePct,
    required this.onTap,
    this.trailingSymbol,
    this.leading,
  });

  final String symbol;
  final String subtitle;
  final double? price;
  final double? changePct;
  final VoidCallback onTap;
  final Widget? trailingSymbol;
  final Widget? leading;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        child: Row(
          children: [
            if (leading != null) ...[leading!, const SizedBox(width: 12)],
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Flexible(child: Text(symbol, style: theme.textTheme.titleSmall)),
                      if (trailingSymbol != null) ...[const SizedBox(width: 6), trailingSymbol!],
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitle,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  formatPrice(price),
                  style: theme.textTheme.bodyMedium?.copyWith(fontFeatures: tabularFigures),
                ),
                const SizedBox(height: 4),
                ChangeBadge(changePct: changePct),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
