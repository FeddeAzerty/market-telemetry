import '../core/api_client.dart';
import '../models/chart.dart';
import '../models/company.dart';
import '../models/json.dart';
import '../models/market.dart';
import '../models/server_status.dart';

const serverWakeTimeout = Duration(seconds: 90);

class MarketRepository {
  const MarketRepository(this._api);

  final ApiClient _api;

  Future<ServerStatus> serverStatus() async =>
      ServerStatus.fromJson(await _api.getJson('/health', const {}, serverWakeTimeout) as Json);

  Future<MarketSummary> summary() async =>
      MarketSummary.fromJson(await _api.getJson('/market/summary') as Json);

  Future<Movers> movers({int limit = 5}) async =>
      Movers.fromJson(await _api.getJson('/market/movers', {'limit': limit}) as Json);

  Future<PriceChart> chart(ChartRange range, {String? symbol, bool compare = false}) async {
    final path = symbol == null
        ? '/market/chart'
        : '/companies/${Uri.encodeComponent(symbol)}/chart';
    final query = {'range': range.code, if (compare) 'compare': 'true'};
    return PriceChart.fromJson(await _api.getJson(path, query) as Json);
  }

  Future<MarketBreadth> breadth() async =>
      MarketBreadth.fromJson(await _api.getJson('/market/breadth') as Json);

  Future<Heatmap> heatmap() async =>
      Heatmap.fromJson(await _api.getJson('/market/heatmap') as Json);

  Uri logoUri(String symbol) => _api.uriFor('/companies/${Uri.encodeComponent(symbol)}/logo');

  Future<CompanyPage> companies(CompaniesQuery query) async =>
      CompanyPage.fromJson(await _api.getJson('/companies', query.toQueryParameters()) as Json);

  Future<List<String>> sectors() async =>
      (await _api.getJson('/companies/sectors') as List<Object?>).cast<String>();

  Future<CompanyDetail> company(String symbol) async => CompanyDetail.fromJson(
    await _api.getJson('/companies/${Uri.encodeComponent(symbol)}') as Json,
  );
}
