import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/providers.dart';

class Disclaimer extends ConsumerWidget {
  const Disclaimer({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final demo = ref.watch(serverStatusProvider).value?.demoData ?? false;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 24),
      child: Text(
        demo
            ? 'Simulated prices for demonstration only. Not financial advice.'
            : 'Prices from Finnhub and Twelve Data and may be delayed. '
                  'For information only. Not financial advice.',
        textAlign: TextAlign.center,
        style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
      ),
    );
  }
}
