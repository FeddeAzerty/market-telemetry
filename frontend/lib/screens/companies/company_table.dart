import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/formatters.dart';
import '../../models/company.dart';
import '../../router.dart';
import '../../theme/app_theme.dart';
import '../../widgets/change_badge.dart';
import 'stale_marker.dart';

class CompanyTable extends StatelessWidget {
  const CompanyTable({super.key, required this.page, required this.query, required this.onSort});

  final CompanyPage page;
  final CompaniesQuery query;
  final ValueChanged<CompanySort> onSort;

  static const _columns = [
    (CompanySort.symbol, 'Ticker', false),
    (CompanySort.name, 'Name', false),
    (CompanySort.sector, 'Sector', false),
    (CompanySort.price, 'Price', true),
    (CompanySort.changePct, 'Change', true),
  ];

  @override
  Widget build(BuildContext context) {
    final numbers = Theme.of(context).textTheme.bodyMedium?.copyWith(fontFeatures: tabularFigures);
    final sortIndex = _columns.indexWhere((c) => c.$1 == query.sort);

    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: SizedBox(
        width: double.infinity,
        child: DataTable(
          key: const Key('company-table'),
          showCheckboxColumn: false,
          sortColumnIndex: sortIndex,
          sortAscending: query.ascending,
          columnSpacing: 24,
          columns: [
            for (final (sort, label, numeric) in _columns)
              DataColumn(label: Text(label), numeric: numeric, onSort: (_, _) => onSort(sort)),
          ],
          rows: [
            for (final row in page.items)
              DataRow(
                key: ValueKey(row.symbol),
                onSelectChanged: (_) => context.go(Routes.company(row.symbol)),
                cells: [
                  DataCell(
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(row.symbol, style: const TextStyle(fontWeight: FontWeight.w600)),
                        if (row.isStale) ...[const SizedBox(width: 6), StaleMarker(asOf: row.asOf)],
                      ],
                    ),
                  ),
                  DataCell(
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 320),
                      child: Text(row.name, overflow: TextOverflow.ellipsis),
                    ),
                  ),
                  DataCell(Text(row.sector ?? '—')),
                  DataCell(Text(formatPrice(row.price), style: numbers)),
                  DataCell(ChangeBadge(changePct: row.changePct)),
                ],
              ),
          ],
        ),
      ),
    );
  }
}
