import 'package:flutter/material.dart';

@immutable
class MarketColors extends ThemeExtension<MarketColors> {
  const MarketColors({required this.gain, required this.loss, required this.neutral});

  final Color gain;
  final Color loss;
  final Color neutral;

  static const light = MarketColors(
    gain: Color(0xFF0B7A3E),
    loss: Color(0xFFC62828),
    neutral: Color(0xFF5F6368),
  );

  static const dark = MarketColors(
    gain: Color(0xFF4ADE80),
    loss: Color(0xFFF87171),
    neutral: Color(0xFF9AA0A6),
  );

  Color forChange(double? value) {
    if (value == null || value == 0) return neutral;
    return value > 0 ? gain : loss;
  }

  @override
  MarketColors copyWith({Color? gain, Color? loss, Color? neutral}) => MarketColors(
    gain: gain ?? this.gain,
    loss: loss ?? this.loss,
    neutral: neutral ?? this.neutral,
  );

  @override
  MarketColors lerp(MarketColors? other, double t) {
    if (other == null) return this;
    return MarketColors(
      gain: Color.lerp(gain, other.gain, t)!,
      loss: Color.lerp(loss, other.loss, t)!,
      neutral: Color.lerp(neutral, other.neutral, t)!,
    );
  }
}

extension MarketTheme on BuildContext {
  MarketColors get marketColors => Theme.of(this).extension<MarketColors>()!;
}

const tabularFigures = [FontFeature.tabularFigures()];

class AppTheme {
  const AppTheme._();

  static const _seed = Color(0xFF1E3A8A);

  static ThemeData light() => _build(Brightness.light, MarketColors.light);

  static ThemeData dark() => _build(Brightness.dark, MarketColors.dark);

  static ThemeData _build(Brightness brightness, MarketColors market) {
    final scheme = ColorScheme.fromSeed(seedColor: _seed, brightness: brightness);
    return ThemeData(
      colorScheme: scheme,
      useMaterial3: true,
      extensions: [market],
      cardTheme: CardThemeData(
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
      ),
    );
  }
}
