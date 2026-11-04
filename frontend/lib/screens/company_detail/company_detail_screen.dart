import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/formatters.dart';
import '../../providers/providers.dart';
import '../../widgets/async_value_view.dart';

class CompanyDetailScreen extends ConsumerWidget {
  const CompanyDetailScreen({super.key, required this.symbol});

  final String symbol;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final detail = ref.watch(companyDetailProvider(symbol));
    return Scaffold(
      appBar: AppBar(title: Text(symbol)),
      body: AsyncValueView(
        value: detail,
        onRetry: () => ref.invalidate(companyDetailProvider(symbol)),
        data: (d) => Center(
          child: Text('${d.name}: ${formatPrice(d.quote?.price)}', key: const Key('detail-text')),
        ),
      ),
    );
  }
}
