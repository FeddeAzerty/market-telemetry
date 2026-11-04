import 'json.dart';

class Quote {
  const Quote({
    required this.price,
    required this.change,
    required this.changePct,
    required this.open,
    required this.high,
    required this.low,
    required this.prevClose,
    required this.asOf,
    required this.isStale,
  });

  factory Quote.fromJson(Json json) => Quote(
    price: readDouble(json['price']),
    change: readDoubleOrNull(json['change']),
    changePct: readDoubleOrNull(json['change_pct']),
    open: readDoubleOrNull(json['open']),
    high: readDoubleOrNull(json['high']),
    low: readDoubleOrNull(json['low']),
    prevClose: readDoubleOrNull(json['prev_close']),
    asOf: readTime(json['as_of']),
    isStale: json['is_stale']! as bool,
  );

  final double price;
  final double? change;
  final double? changePct;
  final double? open;
  final double? high;
  final double? low;
  final double? prevClose;
  final DateTime asOf;
  final bool isStale;
}

class MarketSummary {
  const MarketSummary({
    required this.symbol,
    required this.name,
    required this.isProxy,
    required this.proxyLabel,
    required this.quote,
    required this.marketOpen,
    required this.lastFullRefresh,
  });

  factory MarketSummary.fromJson(Json json) => MarketSummary(
    symbol: json['symbol']! as String,
    name: json['name']! as String,
    isProxy: json['is_proxy']! as bool,
    proxyLabel: json['proxy_label'] as String?,
    quote: json['quote'] == null ? null : Quote.fromJson(json['quote']! as Json),
    marketOpen: json['market_open']! as bool,
    lastFullRefresh: readTimeOrNull(json['last_full_refresh']),
  );

  final String symbol;
  final String name;
  final bool isProxy;
  final String? proxyLabel;
  final Quote? quote;
  final bool marketOpen;
  final DateTime? lastFullRefresh;
}

class Mover {
  const Mover({
    required this.symbol,
    required this.name,
    required this.sector,
    required this.price,
    required this.change,
    required this.changePct,
  });

  factory Mover.fromJson(Json json) => Mover(
    symbol: json['symbol']! as String,
    name: json['name']! as String,
    sector: json['sector'] as String?,
    price: readDouble(json['price']),
    change: readDoubleOrNull(json['change']),
    changePct: readDouble(json['change_pct']),
  );

  final String symbol;
  final String name;
  final String? sector;
  final double price;
  final double? change;
  final double changePct;
}

class Movers {
  const Movers({required this.asOf, required this.gainers, required this.losers});

  factory Movers.fromJson(Json json) => Movers(
    asOf: readTimeOrNull(json['as_of']),
    gainers: readList(json['gainers'], Mover.fromJson),
    losers: readList(json['losers'], Mover.fromJson),
  );

  final DateTime? asOf;
  final List<Mover> gainers;
  final List<Mover> losers;
}
