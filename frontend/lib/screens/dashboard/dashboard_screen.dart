import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../providers/providers.dart';
import '../../widgets/chart_card.dart';
import '../../widgets/disclaimer.dart';
import '../../widgets/heatmap.dart';
import 'movers_card.dart';
import 'summary_card.dart';

const _twoColumnBreakpoint = 1100.0;

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  Future<void> _refresh(WidgetRef ref) async {
    ref
      ..invalidate(marketSummaryProvider)
      ..invalidate(moversProvider)
      ..invalidate(breadthProvider)
      ..invalidate(heatmapProvider)
      ..invalidate(chartProvider);
    await ref.read(marketSummaryProvider.future);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Market Telemetry'),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh),
            onPressed: () => _refresh(ref),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => _refresh(ref),
        child: LayoutBuilder(
          builder: (context, constraints) {
            final wide = constraints.maxWidth >= _twoColumnBreakpoint;
            final content = wide
                ? const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        flex: 3,
                        child: Column(children: [SummaryCard(), SizedBox(height: 16), ChartCard()]),
                      ),
                      SizedBox(width: 16),
                      Expanded(flex: 2, child: MoversCard()),
                    ],
                  )
                : const Column(
                    children: [
                      SummaryCard(),
                      SizedBox(height: 16),
                      ChartCard(),
                      SizedBox(height: 16),
                      MoversCard(),
                    ],
                  );
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 1400),
                    child: Column(
                      children: [content, const SizedBox(height: 16), const HeatmapCard()],
                    ),
                  ),
                ),
                const Disclaimer(),
              ],
            );
          },
        ),
      ),
    );
  }
}
