import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/models/company.dart';
import 'package:market_telemetry/providers/providers.dart';

void main() {
  late ProviderContainer container;
  late CompaniesQueryNotifier notifier;

  CompaniesQuery current() => container.read(companiesQueryProvider);

  setUp(() {
    container = ProviderContainer.test();
    notifier = container.read(companiesQueryProvider.notifier);
  });

  test('starts sorted by symbol ascending on page 1', () {
    expect(current(), const CompaniesQuery());
  });

  test('changing search or sector resets to page 1', () {
    notifier.goToPage(3);
    notifier.setSearch('apple');
    expect((current().search, current().page), ('apple', 1));

    notifier.goToPage(2);
    notifier.setSector('Energy');
    expect((current().sector, current().page), ('Energy', 1));

    notifier.setSector(null);
    expect(current().sector, isNull);
  });

  test('sorting a new column uses a sensible default direction', () {
    notifier.sortBy(CompanySort.changePct);
    expect((current().sort, current().ascending), (CompanySort.changePct, false));

    notifier.sortBy(CompanySort.name);
    expect((current().sort, current().ascending), (CompanySort.name, true));
  });

  test('sorting the same column again flips the direction', () {
    notifier.sortBy(CompanySort.symbol);
    expect(current().ascending, isFalse);

    notifier.sortBy(CompanySort.symbol);
    expect(current().ascending, isTrue);
  });
}
