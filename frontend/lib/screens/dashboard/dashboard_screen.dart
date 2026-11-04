import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/formatters.dart';
import '../../providers/providers.dart';
import '../../widgets/async_value_view.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final summary = ref.watch(marketSummaryProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Market Telemetry')),
      body: AsyncValueView(
        value: summary,
        onRetry: () => ref.invalidate(marketSummaryProvider),
        data: (s) => Center(
          child: Text(
            '${s.proxyLabel ?? s.name}: ${formatPrice(s.quote?.price)} '
            '(${formatSignedPercent(s.quote?.changePct)})',
            key: const Key('summary-text'),
          ),
        ),
      ),
    );
  }
}
