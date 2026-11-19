import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/formatters.dart';
import '../models/market.dart';
import '../providers/providers.dart';
import '../router.dart';
import 'async_value_view.dart';
import 'treemap.dart';

const heatLimitPct = 3.0;
const _heatGain = Color(0xFF15803D);
const _heatLoss = Color(0xFFB91C1C);
const _heatNeutral = Color(0xFF3F4652);
const _sectorHeaderHeight = 18.0;

Color heatColor(double changePct, {double limit = heatLimitPct}) {
  final t = (changePct / limit).clamp(-1.0, 1.0);
  return t >= 0
      ? Color.lerp(_heatNeutral, _heatGain, t)!
      : Color.lerp(_heatNeutral, _heatLoss, -t)!;
}

class HeatmapCard extends ConsumerWidget {
  const HeatmapCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final heatmap = ref.watch(heatmapProvider);
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              runSpacing: 8,
              children: [
                Text('S&P 500 heatmap', style: theme.textTheme.titleMedium),
                const _Legend(),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Size shows company value; colour shows today\'s move.',
              style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
            const SizedBox(height: 12),
            AsyncValueView(
              value: heatmap,
              keepPreviousOnReload: true,
              onRetry: () => ref.invalidate(heatmapProvider),
              loading: const SizedBox(
                height: 200,
                child: Center(child: CircularProgressIndicator()),
              ),
              data: (h) => h.isEmpty
                  ? const Padding(
                      padding: EdgeInsets.symmetric(vertical: 32),
                      child: Center(
                        child: Text('Company sizes are still loading. Check back shortly.'),
                      ),
                    )
                  : LayoutBuilder(
                      builder: (context, constraints) {
                        final size = Size(
                          constraints.maxWidth,
                          constraints.maxWidth >= 700 ? 520 : 440,
                        );
                        return SizedBox.fromSize(
                          size: size,
                          child: HeatmapView(heatmap: h, size: size),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

class HeatmapView extends StatelessWidget {
  const HeatmapView({super.key, required this.heatmap, required this.size});

  final Heatmap heatmap;
  final Size size;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final sectors = heatmap.sectors;
    final sectorRects = squarify([for (final s in sectors) s.marketCap], Offset.zero & size);
    final children = <Widget>[];

    for (var i = 0; i < sectors.length; i++) {
      final sector = sectors[i];
      final rect = sectorRects[i];
      if (rect.width < 2 || rect.height < 2) continue;
      final header = rect.height > 48 && rect.width > 64 ? _sectorHeaderHeight : 0.0;
      final inner = Rect.fromLTRB(
        rect.left + 1,
        rect.top + header,
        rect.right - 1,
        rect.bottom - 1,
      );
      final tileRects = squarify([for (final c in sector.companies) c.marketCap], inner);

      if (header > 0) {
        children.add(
          Positioned.fromRect(
            rect: Rect.fromLTWH(rect.left + 2, rect.top, rect.width - 4, header),
            child: Text(
              '${sector.sector} ${formatSignedPercent(sector.changePct)}',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: theme.textTheme.labelSmall?.copyWith(fontWeight: FontWeight.w600),
            ),
          ),
        );
      }
      for (var j = 0; j < sector.companies.length; j++) {
        final tileRect = tileRects[j];
        if (tileRect.width < 1 || tileRect.height < 1) continue;
        children.add(
          Positioned.fromRect(
            rect: tileRect.deflate(0.5),
            child: _Tile(tile: sector.companies[j]),
          ),
        );
      }
    }

    return Semantics(
      label:
          'Heatmap of ${sectors.length} sectors, sized by company value and coloured by daily change',
      child: Stack(children: children),
    );
  }
}

class _Tile extends StatelessWidget {
  const _Tile({required this.tile});

  final HeatmapTile tile;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message:
          '${tile.symbol} · ${tile.name}\n'
          '${formatPrice(tile.price)}  ${formatSignedPercent(tile.changePct)}',
      waitDuration: const Duration(milliseconds: 250),
      child: Material(
        key: Key('heat-${tile.symbol}'),
        color: heatColor(tile.changePct),
        child: InkWell(
          onTap: () => context.go(Routes.company(tile.symbol)),
          child: LayoutBuilder(
            builder: (context, constraints) {
              final w = constraints.maxWidth;
              final h = constraints.maxHeight;
              if (w < 30 || h < 16) return const SizedBox.expand();
              final fontSize = (math.min(w / 4, h / 2.6)).clamp(9.0, 22.0);
              return Center(
                child: Padding(
                  padding: const EdgeInsets.all(2),
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          tile.symbol,
                          style: TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.w700,
                            fontSize: fontSize,
                          ),
                        ),
                        if (h >= 34)
                          Text(
                            formatSignedPercent(tile.changePct),
                            style: TextStyle(color: Colors.white, fontSize: fontSize * 0.75),
                          ),
                      ],
                    ),
                  ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}

class _Legend extends StatelessWidget {
  const _Legend();

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.labelSmall;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text('−${heatLimitPct.toStringAsFixed(0)}%', style: style),
        const SizedBox(width: 6),
        Container(
          width: 96,
          height: 8,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(4),
            gradient: LinearGradient(
              colors: [heatColor(-heatLimitPct), heatColor(0), heatColor(heatLimitPct)],
            ),
          ),
        ),
        const SizedBox(width: 6),
        Text('+${heatLimitPct.toStringAsFixed(0)}%', style: style),
      ],
    );
  }
}
