import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/core/formatters.dart';

void main() {
  test('prices use dollars, cents and thousands separators', () {
    expect(formatPrice(1077.03), r'$1,077.03');
    expect(formatPrice(null), '—');
  });

  test('changes carry an explicit sign', () {
    expect(formatSignedPercent(1.8241), '+1.82%');
    expect(formatSignedPercent(-24.0062), '−24.01%');
    expect(formatSignedPercent(0), '0.00%');
    expect(formatSignedChange(-3.5), r'−$3.50');
    expect(formatSignedChange(null), '—');
  });

  test('daily labels use the trading date, whatever the local time zone', () {
    final tradingDate = DateTime.utc(2026, 11, 4);

    expect(formatDay(tradingDate), 'Nov 4');
    expect(formatMonth(tradingDate), "Nov '26");
  });
}
