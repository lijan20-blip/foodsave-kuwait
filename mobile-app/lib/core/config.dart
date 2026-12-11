/// Build-time configuration. Override with:
///   flutter run --dart-define=API_BASE=http://10.0.2.2:8000   (omit for offline demo mode)
/// (10.0.2.2 is the host machine from the Android emulator; use your LAN IP on a physical device.)
class AppConfig {
  /// Leave API_BASE empty to build the self-contained demo app (bundled demo data, no server needed).
  static const apiBase = String.fromEnvironment('API_BASE', defaultValue: '');
  static bool get demoMode => apiBase.isEmpty;

  /// Google Maps needs an API key in the Android manifest; without it the native SDK crashes the app.
  /// CI sets MAPS_ENABLED=true only when the MAPS_API_KEY secret exists. Otherwise a built-in map is used.
  static const mapsEnabled = bool.fromEnvironment('MAPS_ENABLED');
  static const appName = 'FoodSave Kuwait';
  static const defaultLat = 29.3375; // Hawalli
  static const defaultLng = 48.0013;

  /// Resolve server-relative asset URLs (e.g. /assets/food/x.jpg).
  static String imageUrl(String? path) {
    if (path == null || path.isEmpty) return '';
    if (path.startsWith('http')) return path;
    return '$apiBase$path';
  }

  /// Bundled fallback image for a server image path.
  static String? bundledImage(String? path) {
    if (path == null) return null;
    final m = RegExp(r'/assets/food/([\w-]+\.jpg)$').firstMatch(path);
    return m == null ? null : 'assets/food/${m.group(1)}';
  }
}
