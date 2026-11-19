import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/company.dart';
import '../../providers/providers.dart';
import '../../widgets/async_value_view.dart';
import 'company_list.dart';
import 'company_table.dart';

const _tableBreakpoint = 840.0;
const _searchDebounce = Duration(milliseconds: 300);

class CompaniesScreen extends ConsumerWidget {
  const CompaniesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final page = ref.watch(companiesProvider);
    final query = ref.watch(companiesQueryProvider);
    final notifier = ref.read(companiesQueryProvider.notifier);
    final total = page.value?.total;

    return Scaffold(
      appBar: AppBar(
        title: Text(total == null ? 'S&P 500 Companies' : 'S&P 500 Companies ($total)'),
        actions: [
          if (MediaQuery.sizeOf(context).width < _tableBreakpoint)
            _SortMenu(query: query, onSort: notifier.sortBy),
        ],
        bottom: page.isLoading && page.hasValue
            ? const PreferredSize(
                preferredSize: Size.fromHeight(2),
                child: LinearProgressIndicator(minHeight: 2),
              )
            : null,
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
            child: _SearchField(initial: query.search, onChanged: notifier.setSearch),
          ),
          _SectorChips(selected: query.sector, onSelected: notifier.setSector),
          const SizedBox(height: 8),
          Expanded(
            child: AsyncValueView(
              value: page,
              keepPreviousOnReload: true,
              onRetry: () => ref.invalidate(companiesProvider),
              data: (p) {
                if (p.items.isEmpty) return _EmptyResults(query: query);
                return LayoutBuilder(
                  builder: (context, constraints) => constraints.maxWidth >= _tableBreakpoint
                      ? CompanyTable(page: p, query: query, onSort: notifier.sortBy)
                      : CompanyList(page: p),
                );
              },
            ),
          ),
          if (page.value case final CompanyPage p when p.pageCount > 1)
            _Pager(page: p, onPage: notifier.goToPage),
        ],
      ),
    );
  }
}

class _SearchField extends StatefulWidget {
  const _SearchField({required this.initial, required this.onChanged});

  final String initial;
  final ValueChanged<String> onChanged;

  @override
  State<_SearchField> createState() => _SearchFieldState();
}

class _SearchFieldState extends State<_SearchField> {
  late final _controller = TextEditingController(text: widget.initial);
  Timer? _debounce;

  void _onChanged(String value) {
    _debounce?.cancel();
    _debounce = Timer(_searchDebounce, () => widget.onChanged(value));
    setState(() {});
  }

  void _clear() {
    _debounce?.cancel();
    _controller.clear();
    widget.onChanged('');
    setState(() {});
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return TextField(
      key: const Key('company-search'),
      controller: _controller,
      onChanged: _onChanged,
      textInputAction: TextInputAction.search,
      decoration: InputDecoration(
        hintText: 'Search by ticker or company name',
        prefixIcon: const Icon(Icons.search),
        suffixIcon: _controller.text.isEmpty
            ? null
            : IconButton(tooltip: 'Clear search', icon: const Icon(Icons.close), onPressed: _clear),
      ),
    );
  }
}

class _SectorChips extends ConsumerWidget {
  const _SectorChips({required this.selected, required this.onSelected});

  final String? selected;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final sectors = ref.watch(sectorsProvider).value ?? const <String>[];
    return SizedBox(
      height: 40,
      child: ListView(
        key: const Key('sector-chips'),
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 16),
        children: [
          ChoiceChip(
            label: const Text('All sectors'),
            selected: selected == null,
            onSelected: (_) => onSelected(null),
          ),
          for (final sector in sectors)
            Padding(
              padding: const EdgeInsets.only(left: 8),
              child: ChoiceChip(
                label: Text(sector),
                selected: selected == sector,
                onSelected: (on) => onSelected(on ? sector : null),
              ),
            ),
        ],
      ),
    );
  }
}

class _SortMenu extends StatelessWidget {
  const _SortMenu({required this.query, required this.onSort});

  final CompaniesQuery query;
  final ValueChanged<CompanySort> onSort;

  static const _labels = {
    CompanySort.symbol: 'Ticker',
    CompanySort.name: 'Name',
    CompanySort.sector: 'Sector',
    CompanySort.price: 'Price',
    CompanySort.changePct: 'Daily change',
    CompanySort.marketCap: 'Market cap',
  };

  @override
  Widget build(BuildContext context) {
    return PopupMenuButton<CompanySort>(
      tooltip: 'Sort',
      icon: const Icon(Icons.sort),
      onSelected: onSort,
      itemBuilder: (context) => [
        for (final entry in _labels.entries)
          CheckedPopupMenuItem(
            value: entry.key,
            checked: query.sort == entry.key,
            child: Text(
              query.sort == entry.key
                  ? '${entry.value} (${query.ascending ? 'ascending' : 'descending'})'
                  : entry.value,
            ),
          ),
      ],
    );
  }
}

class _Pager extends StatelessWidget {
  const _Pager({required this.page, required this.onPage});

  final CompanyPage page;
  final ValueChanged<int> onPage;

  @override
  Widget build(BuildContext context) {
    final first = (page.page - 1) * page.pageSize + 1;
    final last = (first + page.items.length - 1).clamp(first, page.total);
    return Material(
      color: Theme.of(context).colorScheme.surfaceContainerLow,
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              Flexible(child: Text('$first–$last of ${page.total}', textAlign: TextAlign.end)),
              const SizedBox(width: 8),
              IconButton(
                tooltip: 'Previous page',
                icon: const Icon(Icons.chevron_left),
                onPressed: page.page > 1 ? () => onPage(page.page - 1) : null,
              ),
              IconButton(
                tooltip: 'Next page',
                icon: const Icon(Icons.chevron_right),
                onPressed: page.page < page.pageCount ? () => onPage(page.page + 1) : null,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _EmptyResults extends StatelessWidget {
  const _EmptyResults({required this.query});

  final CompaniesQuery query;

  @override
  Widget build(BuildContext context) {
    final search = query.search.trim();
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          search.isEmpty
              ? 'No companies in this sector.'
              : 'No companies match "$search"${query.sector == null ? '' : ' in ${query.sector}'}.',
          textAlign: TextAlign.center,
        ),
      ),
    );
  }
}
