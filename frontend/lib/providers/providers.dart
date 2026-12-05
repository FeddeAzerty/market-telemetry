import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/env.dart';
import '../core/api_client.dart';
import '../core/retry.dart';
import '../data/market_repository.dart';
import '../models/chart.dart';
import '../models/company.dart';
import '../models/market.dart';
import '../models/server_status.dart';

typedef ChartRequest = ({String? symbol, ChartRange range, bool compare});

const openMarketRefresh = Duration(seconds: 60);
const closedMarketRefresh = Duration(minutes: 10);

extension AutoRefresh on Ref {
  void refreshAfter(Duration interval) {
    final timer = Timer(interval, invalidateSelf);
    onDispose(timer.cancel);
  }

  void refreshWithMarket() {
    final open = read(marketSummaryProvider).value?.marketOpen ?? false;
    refreshAfter(open ? openMarketRefresh : closedMarketRefresh);
  }
}

final apiClientProvider = Provider<ApiClient>((ref) {
  final client = ApiClient(baseUrl: Env.apiBaseUrl);
  ref.onDispose(client.close);
  return client;
});

final marketRepositoryProvider = Provider<MarketRepository>(
  (ref) => MarketRepository(ref.watch(apiClientProvider)),
);

final serverStatusProvider = FutureProvider<ServerStatus>(
  (ref) => ref.watch(marketRepositoryProvider).serverStatus(),
  retry: wakeRetry,
);

final marketSummaryProvider = FutureProvider.autoDispose<MarketSummary>((ref) async {
  final summary = await ref.watch(marketRepositoryProvider).summary();
  ref.refreshAfter(summary.marketOpen ? openMarketRefresh : closedMarketRefresh);
  return summary;
});

final moversProvider = FutureProvider.autoDispose<Movers>((ref) async {
  final movers = await ref.watch(marketRepositoryProvider).movers();
  ref.refreshWithMarket();
  return movers;
});

final chartProvider = FutureProvider.autoDispose.family<PriceChart, ChartRequest>((
  ref,
  request,
) async {
  final chart = await ref
      .watch(marketRepositoryProvider)
      .chart(request.range, symbol: request.symbol, compare: request.compare);
  if (request.range.isIntraday) ref.refreshWithMarket();
  return chart;
});

final sectorsProvider = FutureProvider<List<String>>(
  (ref) => ref.watch(marketRepositoryProvider).sectors(),
);

class CompaniesQueryNotifier extends Notifier<CompaniesQuery> {
  @override
  CompaniesQuery build() => const CompaniesQuery();

  void setSearch(String search) => state = state.copyWith(search: search, page: 1);

  void setSector(String? sector) => state = state.copyWith(sector: () => sector, page: 1);

  void sortBy(CompanySort sort) {
    final ascending = state.sort == sort ? !state.ascending : _defaultAscending(sort);
    state = state.copyWith(sort: sort, ascending: ascending, page: 1);
  }

  void goToPage(int page) => state = state.copyWith(page: page);

  static bool _defaultAscending(CompanySort sort) =>
      !{CompanySort.changePct, CompanySort.price, CompanySort.marketCap}.contains(sort);
}

final companiesQueryProvider = NotifierProvider<CompaniesQueryNotifier, CompaniesQuery>(
  CompaniesQueryNotifier.new,
);

final companiesProvider = FutureProvider.autoDispose<CompanyPage>(
  (ref) => ref.watch(marketRepositoryProvider).companies(ref.watch(companiesQueryProvider)),
);

final companyDetailProvider = FutureProvider.autoDispose.family<CompanyDetail, String>((
  ref,
  symbol,
) async {
  final detail = await ref.watch(marketRepositoryProvider).company(symbol);
  ref.refreshWithMarket();
  return detail;
});

final breadthProvider = FutureProvider.autoDispose<MarketBreadth>((ref) async {
  final breadth = await ref.watch(marketRepositoryProvider).breadth();
  ref.refreshWithMarket();
  return breadth;
});

final heatmapProvider = FutureProvider.autoDispose<Heatmap>((ref) async {
  final heatmap = await ref.watch(marketRepositoryProvider).heatmap();
  ref.refreshWithMarket();
  return heatmap;
});
