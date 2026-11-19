import 'dart:math' as math;
import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:market_telemetry/widgets/treemap.dart';

const bounds = Rect.fromLTWH(0, 0, 600, 400);

double area(Rect r) => r.width * r.height;

void main() {
  test('areas are proportional to the values and fill the bounds', () {
    final values = <double>[500, 300, 120, 50, 20, 10];
    final rects = squarify(values, bounds);
    final total = values.reduce((a, b) => a + b);

    for (var i = 0; i < values.length; i++) {
      expect(area(rects[i]), closeTo(area(bounds) * values[i] / total, 0.01));
    }
    expect(rects.map(area).reduce((a, b) => a + b), closeTo(area(bounds), 0.01));
  });

  test('every rectangle stays inside the bounds', () {
    final rects = squarify([7.0, 6, 6, 4, 3, 2, 2, 1], bounds);

    for (final r in rects) {
      expect(r.left, greaterThanOrEqualTo(-1e-6));
      expect(r.top, greaterThanOrEqualTo(-1e-6));
      expect(r.right, lessThanOrEqualTo(bounds.right + 1e-6));
      expect(r.bottom, lessThanOrEqualTo(bounds.bottom + 1e-6));
    }
  });

  test('rectangles do not overlap', () {
    final rects = squarify([9.0, 7, 5, 5, 3, 2, 1, 1, 1], bounds);

    for (var i = 0; i < rects.length; i++) {
      for (var j = i + 1; j < rects.length; j++) {
        final overlap = rects[i].intersect(rects[j]);
        final shared = overlap.width > 1e-6 && overlap.height > 1e-6 ? area(overlap) : 0.0;
        expect(shared, lessThan(1e-6), reason: '$i overlaps $j');
      }
    }
  });

  test('tiles stay close to square for even values', () {
    final rects = squarify(List.filled(16, 1.0), const Rect.fromLTWH(0, 0, 400, 400));

    for (final r in rects) {
      expect(math.max(r.width / r.height, r.height / r.width), lessThan(2));
    }
  });

  test('results keep the input order', () {
    final rects = squarify([1.0, 100], bounds);

    expect(area(rects[1]), greaterThan(area(rects[0])));
  });

  test('zero, negative and empty inputs produce empty rectangles', () {
    expect(squarify([], bounds), isEmpty);
    expect(squarify([0.0, -5], bounds), [Rect.zero, Rect.zero]);
    expect(squarify([3.0, 0], bounds)[1], Rect.zero);
    expect(squarify([3.0], bounds).single, bounds);
    expect(squarify([3.0], Rect.zero).single, Rect.zero);
  });
}
