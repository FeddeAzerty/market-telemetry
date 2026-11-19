import 'dart:math' as math;
import 'dart:ui';

List<Rect> squarify(List<double> values, Rect bounds) {
  final result = List<Rect>.filled(values.length, Rect.zero);
  final order = [
    for (var i = 0; i < values.length; i++)
      if (values[i] > 0) i,
  ]..sort((a, b) => values[b].compareTo(values[a]));
  final total = order.fold<double>(0, (sum, i) => sum + values[i]);
  if (total <= 0 || bounds.isEmpty) return result;

  final scale = bounds.width * bounds.height / total;
  final areas = [for (final i in order) values[i] * scale];
  var remaining = bounds;
  var row = <int>[];
  var next = 0;

  while (next < areas.length) {
    final side = math.min(remaining.width, remaining.height);
    final candidate = [...row, next];
    if (row.isEmpty || _worstRatio(candidate, areas, side) <= _worstRatio(row, areas, side)) {
      row = candidate;
      next++;
    } else {
      remaining = _layoutRow(row, areas, remaining, order, result);
      row = [];
    }
  }
  if (row.isNotEmpty) _layoutRow(row, areas, remaining, order, result);
  return result;
}

double _worstRatio(List<int> row, List<double> areas, double side) {
  final rowAreas = row.map((i) => areas[i]);
  final sum = rowAreas.fold<double>(0, (a, b) => a + b);
  final largest = rowAreas.reduce(math.max);
  final smallest = rowAreas.reduce(math.min);
  final sideSquared = side * side;
  return math.max(sideSquared * largest / (sum * sum), sum * sum / (sideSquared * smallest));
}

Rect _layoutRow(List<int> row, List<double> areas, Rect rect, List<int> order, List<Rect> out) {
  final sum = row.fold<double>(0, (a, i) => a + areas[i]);
  if (rect.width >= rect.height) {
    final width = sum / rect.height;
    var top = rect.top;
    for (final i in row) {
      final height = areas[i] / width;
      out[order[i]] = Rect.fromLTWH(rect.left, top, width, height);
      top += height;
    }
    return Rect.fromLTRB(rect.left + width, rect.top, rect.right, rect.bottom);
  }
  final height = sum / rect.width;
  var left = rect.left;
  for (final i in row) {
    final width = areas[i] / height;
    out[order[i]] = Rect.fromLTWH(left, rect.top, width, height);
    left += width;
  }
  return Rect.fromLTRB(rect.left, rect.top + height, rect.right, rect.bottom);
}
