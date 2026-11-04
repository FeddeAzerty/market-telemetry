import '../core/api_client.dart';
import '../models/chart.dart';
import '../models/company.dart';
import '../models/json.dart';
import '../models/market.dart';

class MarketRepository {
  const MarketRepository(this._api);

  final ApiClient _api;

  Future<MarketSummary> summary() async =>
      MarketSummary.fromJson(await _api.getJson('/market/summary') as Json);

  Future<Movers> movers({int limit = 5}) async =>
      Movers.fromJson(await _api.getJson('/market/movers', {'limit': limit}) as Json);

  Future<PriceChart> chart(ChartRange range, {String? symbol}) async {
    final path = symbol == null
        ? '/market/chart'
        : '/companies/${Uri.encodeComponent(symbol)}/chart';
    return PriceChart.fromJson(await _api.getJson(path, {'range': range.code}) as Json);
  }

  Future<CompanyPage> companies(CompaniesQuery query) async =>
      CompanyPage.fromJson(await _api.getJson('/companies', query.toQueryParameters()) as Json);

  Future<List<String>> sectors() async =>
      (await _api.getJson('/companies/sectors') as List<Object?>).cast<String>();

  Future<CompanyDetail> company(String symbol) async => CompanyDetail.fromJson(
    await _api.getJson('/companies/${Uri.encodeComponent(symbol)}') as Json,
  );
}
