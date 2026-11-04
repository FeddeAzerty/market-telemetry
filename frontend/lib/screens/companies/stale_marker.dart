import 'package:flutter/material.dart';

import '../../core/formatters.dart';

class StaleMarker extends StatelessWidget {
  const StaleMarker({super.key, required this.asOf});

  final DateTime? asOf;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: asOf == null
          ? 'No price yet'
          : 'Last price from ${formatAsOf(asOf!)}. The stock may be halted or delisted.',
      child: Icon(Icons.schedule, size: 16, color: Theme.of(context).colorScheme.outline),
    );
  }
}
