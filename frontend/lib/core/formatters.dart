import 'package:intl/intl.dart';

final _price = NumberFormat.currency(symbol: r'$', decimalDigits: 2);
final _compactPrice = NumberFormat.compactSimpleCurrency(decimalDigits: 2);
final _percent = NumberFormat('0.00');
final _dateTime = DateFormat('MMM d, h:mm a');
final _time = DateFormat('h:mm a');
final _day = DateFormat('MMM d');
final _month = DateFormat("MMM ''yy");

String formatPrice(double? value) => value == null ? '—' : _price.format(value);

String formatCompactPrice(double value) => _compactPrice.format(value);

String formatSignedPercent(double? value) {
  if (value == null) return '—';
  final sign = value > 0 ? '+' : (value < 0 ? '−' : '');
  return '$sign${_percent.format(value.abs())}%';
}

String formatSignedChange(double? value) {
  if (value == null) return '—';
  final sign = value > 0 ? '+' : (value < 0 ? '−' : '');
  return '$sign${_price.format(value.abs())}';
}

String formatAsOf(DateTime moment) => _dateTime.format(moment.toLocal());

String formatTime(DateTime moment) => _time.format(moment.toLocal());

String formatDay(DateTime tradingDate) => _day.format(tradingDate.toUtc());

String formatMonth(DateTime tradingDate) => _month.format(tradingDate.toUtc());

String formatMarketCap(double? value) => value == null ? '—' : _compactPrice.format(value);
