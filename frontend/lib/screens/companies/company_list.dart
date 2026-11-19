import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../models/company.dart';
import '../../router.dart';
import '../../widgets/company_logo.dart';
import '../../widgets/quote_row.dart';
import 'stale_marker.dart';

class CompanyList extends StatelessWidget {
  const CompanyList({super.key, required this.page});

  final CompanyPage page;

  @override
  Widget build(BuildContext context) {
    return ListView.separated(
      key: const Key('company-list'),
      itemCount: page.items.length,
      separatorBuilder: (_, _) => const Divider(height: 1, indent: 16, endIndent: 16),
      itemBuilder: (context, index) {
        final row = page.items[index];
        return QuoteRow(
          key: ValueKey(row.symbol),
          symbol: row.symbol,
          subtitle: [row.name, ?row.sector].join(' · '),
          price: row.price,
          changePct: row.changePct,
          leading: CompanyLogo(symbol: row.symbol, hasLogo: row.hasLogo),
          trailingSymbol: row.isStale ? StaleMarker(asOf: row.asOf) : null,
          onTap: () => context.go(Routes.company(row.symbol)),
        );
      },
    );
  }
}
