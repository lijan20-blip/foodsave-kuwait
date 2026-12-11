import 'package:flutter/material.dart';

/// FoodSave Kuwait brand system (Material 3).
class Brand {
  static const emerald = Color(0xFF059669);
  static const forest = Color(0xFF064E3B);
  static const mint = Color(0xFFD1FAE5);
  static const lime = Color(0xFF84CC16);
  static const orange = Color(0xFFF59E0B);
  static const bg = Color(0xFFF8FAFC);
  static const ink = Color(0xFF0F172A);
  static const red = Color(0xFFDC2626);
  static const muted = Color(0xFF64748B);
}

ThemeData buildTheme(Brightness brightness, String lang) {
  final dark = brightness == Brightness.dark;
  final scheme = ColorScheme.fromSeed(
    seedColor: Brand.emerald,
    brightness: brightness,
    primary: Brand.emerald,
    secondary: Brand.lime,
    tertiary: Brand.orange,
    error: Brand.red,
    surface: dark ? const Color(0xFF121B2E) : Colors.white,
  );
  // Inter for English, Tajawal for Arabic — bundle the fonts (see README) or they fall back to the system font.
  final family = lang == 'ar' ? 'Tajawal' : 'Inter';
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    fontFamily: family,
    scaffoldBackgroundColor: dark ? const Color(0xFF0B1220) : Brand.bg,
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      foregroundColor: dark ? Colors.white : Brand.ink,
      titleTextStyle: TextStyle(
          fontFamily: family, fontSize: 22, fontWeight: FontWeight.w800, color: dark ? Colors.white : Brand.ink),
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: scheme.surface,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      margin: EdgeInsets.zero,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        textStyle: TextStyle(fontFamily: family, fontWeight: FontWeight.w700, fontSize: 16),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: scheme.surface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
    ),
    chipTheme: ChipThemeData(shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999))),
    navigationBarTheme: NavigationBarThemeData(
      indicatorColor: Brand.mint,
      labelTextStyle: WidgetStatePropertyAll(TextStyle(fontFamily: family, fontSize: 12, fontWeight: FontWeight.w600)),
    ),
  );
}
