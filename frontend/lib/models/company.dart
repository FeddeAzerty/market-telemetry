import 'json.dart';
import 'market.dart';

enum CompanySort {
  symbol('symbol'),
  name('name'),
  sector('sector'),
  price('price'),
  changePct('change_pct');

  const CompanySort(this.apiName);

  final String apiName;
}

class CompaniesQuery {
  const CompaniesQuery({
    this.search = '',
    this.sector,
    this.sort = CompanySort.symbol,
    this.ascending = true,
    this.page = 1,
    this.pageSize = 50,
  });

  final String search;
  final String? sector;
  final CompanySort sort;
  final bool ascending;
  final int page;
  final int pageSize;

  Map<String, Object?> toQueryParameters() => {
    'search': search.trim(),
    'sector': sector,
    'sort': sort.apiName,
    'order': ascending ? 'asc' : 'desc',
    'page': page,
    'page_size': pageSize,
  };

  CompaniesQuery copyWith({
    String? search,
    String? Function()? sector,
    CompanySort? sort,
    bool? ascending,
    int? page,
  }) => CompaniesQuery(
    search: search ?? this.search,
    sector: sector == null ? this.sector : sector(),
    sort: sort ?? this.sort,
    ascending: ascending ?? this.ascending,
    page: page ?? this.page,
    pageSize: pageSize,
  );

  @override
  bool operator ==(Object other) =>
      other is CompaniesQuery &&
      other.search == search &&
      other.sector == sector &&
      other.sort == sort &&
      other.ascending == ascending &&
      other.page == page &&
      other.pageSize == pageSize;

  @override
  int get hashCode => Object.hash(search, sector, sort, ascending, page, pageSize);
}

class CompanyRow {
  const CompanyRow({
    required this.symbol,
    required this.name,
    required this.sector,
    required this.price,
    required this.changePct,
    required this.asOf,
    required this.isStale,
  });

  factory CompanyRow.fromJson(Json json) => CompanyRow(
    symbol: json['symbol']! as String,
    name: json['name']! as String,
    sector: json['sector'] as String?,
    price: readDoubleOrNull(json['price']),
    changePct: readDoubleOrNull(json['change_pct']),
    asOf: readTimeOrNull(json['as_of']),
    isStale: json['is_stale']! as bool,
  );

  final String symbol;
  final String name;
  final String? sector;
  final double? price;
  final double? changePct;
  final DateTime? asOf;
  final bool isStale;
}

class CompanyPage {
  const CompanyPage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
  });

  factory CompanyPage.fromJson(Json json) => CompanyPage(
    items: readList(json['items'], CompanyRow.fromJson),
    total: json['total']! as int,
    page: json['page']! as int,
    pageSize: json['page_size']! as int,
  );

  final List<CompanyRow> items;
  final int total;
  final int page;
  final int pageSize;

  int get pageCount => total == 0 ? 1 : (total / pageSize).ceil();
}

class CompanyDetail {
  const CompanyDetail({
    required this.symbol,
    required this.name,
    required this.sector,
    required this.subIndustry,
    required this.quote,
  });

  factory CompanyDetail.fromJson(Json json) => CompanyDetail(
    symbol: json['symbol']! as String,
    name: json['name']! as String,
    sector: json['sector'] as String?,
    subIndustry: json['sub_industry'] as String?,
    quote: json['quote'] == null ? null : Quote.fromJson(json['quote']! as Json),
  );

  final String symbol;
  final String name;
  final String? sector;
  final String? subIndustry;
  final Quote? quote;
}
