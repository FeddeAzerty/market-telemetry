import 'json.dart';

enum ChartRange {
  day('1D'),
  month('1M'),
  year('1Y');

  const ChartRange(this.code);

  final String code;

  bool get isIntraday => this == ChartRange.day;
}

class ChartPoint {
  const ChartPoint({required this.ts, required this.close});

  factory ChartPoint.fromJson(Json json) =>
      ChartPoint(ts: readTime(json['ts']), close: readDouble(json['close']));

  final DateTime ts;
  final double close;
}

class PriceChart {
  const PriceChart({
    required this.symbol,
    required this.range,
    required this.interval,
    required this.points,
    required this.baseline,
    required this.change,
    required this.changePct,
  });

  factory PriceChart.fromJson(Json json) => PriceChart(
    symbol: json['symbol']! as String,
    range: ChartRange.values.firstWhere((r) => r.code == json['range']),
    interval: json['interval']! as String,
    points: readList(json['points'], ChartPoint.fromJson),
    baseline: readDoubleOrNull(json['baseline']),
    change: readDoubleOrNull(json['change']),
    changePct: readDoubleOrNull(json['change_pct']),
  );

  final String symbol;
  final ChartRange range;
  final String interval;
  final List<ChartPoint> points;
  final double? baseline;
  final double? change;
  final double? changePct;

  bool get isEmpty => points.isEmpty;
}
