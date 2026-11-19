import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/providers.dart';

class CompanyLogo extends ConsumerWidget {
  const CompanyLogo({super.key, required this.symbol, required this.hasLogo, this.size = 32});

  final String symbol;
  final bool hasLogo;
  final double size;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final fallback = _Initial(symbol: symbol, size: size);
    if (!hasLogo) return fallback;

    final uri = ref.watch(marketRepositoryProvider).logoUri(symbol);
    final pixels = (size * MediaQuery.devicePixelRatioOf(context)).round();
    return ClipRRect(
      borderRadius: BorderRadius.circular(size * 0.22),
      child: Container(
        width: size,
        height: size,
        color: Colors.white,
        padding: EdgeInsets.all(size * 0.1),
        child: Image.network(
          uri.toString(),
          fit: BoxFit.contain,
          cacheWidth: pixels,
          semanticLabel: '$symbol logo',
          errorBuilder: (context, error, stackTrace) => fallback,
        ),
      ),
    );
  }
}

class _Initial extends StatelessWidget {
  const _Initial({required this.symbol, required this.size});

  final String symbol;
  final double size;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      key: Key('logo-fallback-$symbol'),
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: scheme.secondaryContainer,
        borderRadius: BorderRadius.circular(size * 0.22),
      ),
      child: Text(
        symbol.isEmpty ? '?' : symbol[0],
        style: TextStyle(
          color: scheme.onSecondaryContainer,
          fontWeight: FontWeight.w700,
          fontSize: size * 0.45,
        ),
      ),
    );
  }
}
