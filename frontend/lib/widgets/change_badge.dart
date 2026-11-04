import 'package:flutter/material.dart';

import '../core/formatters.dart';
import '../theme/app_theme.dart';

class ChangeBadge extends StatelessWidget {
  const ChangeBadge({super.key, required this.changePct, this.change, this.large = false});

  final double? changePct;
  final double? change;
  final bool large;

  @override
  Widget build(BuildContext context) {
    final color = context.marketColors.forChange(changePct);
    final pct = changePct ?? 0;
    final icon = pct > 0
        ? Icons.arrow_upward_rounded
        : (pct < 0 ? Icons.arrow_downward_rounded : Icons.remove_rounded);
    final style =
        (large ? Theme.of(context).textTheme.titleMedium : Theme.of(context).textTheme.labelLarge)!
            .copyWith(color: color, fontWeight: FontWeight.w600, fontFeatures: tabularFigures);
    final text = change == null
        ? formatSignedPercent(changePct)
        : '${formatSignedChange(change)} (${formatSignedPercent(changePct)})';

    return Semantics(
      label: 'Change ${formatSignedPercent(changePct)}',
      child: Container(
        padding: EdgeInsets.symmetric(horizontal: large ? 10 : 8, vertical: large ? 4 : 2),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(8),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: large ? 18 : 14, color: color),
            const SizedBox(width: 2),
            Flexible(child: Text(text, style: style)),
          ],
        ),
      ),
    );
  }
}
