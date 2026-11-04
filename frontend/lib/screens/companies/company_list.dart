import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../models/company.dart';
import '../../router.dart';
import '../../theme/app_theme.dart';
import '../../widgets/change_badge.dart';
import 'stale_marker.dart';

class CompanyList extends StatelessWidget {
  const CompanyList({super.key, required this.page});

  final CompanyPage page;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView.separated(
      key: const Key('company-list'),
      itemCount: page.items.length,
      separatorBuilder: (_, _) => const Divider(height: 1, indent: 16, endIndent: 16),
      itemBuilder: (context, index) {
        final row = page.items[index];
        return ListTile(
          key: ValueKey(row.symbol),
          onTap: () => context.go(Routes.company(row.symbol)),
          title: Row(
            children: [
              Text(row.symbol, style: theme.textTheme.titleSmall),
              if (row.isStale) ...[const SizedBox(width: 6), StaleMarker(asOf: row.asOf)],
            ],
          ),
          subtitle: Text(
            [row.name, ?row.sector].join(' · '),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
          trailing: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                formatPrice(row.price),
                style: theme.textTheme.bodyMedium?.copyWith(fontFeatures: tabularFigures),
              ),
              const SizedBox(height: 2),
              ChangeBadge(changePct: row.changePct),
            ],
          ),
        );
      },
    );
  }
}
