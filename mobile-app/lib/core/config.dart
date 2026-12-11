/// Build-time configuration. Override with:
///   flutter run --dart-define=API_BASE=http://10.0.2.2:8000   (omit for offline demo mode)
/// (10.0.2.2 is the host machine from the Android emulator; use your LAN IP on a physical device.)
class AppConfig {
  /// Leave API_BASE empty to build the self-contained demo app (bundled demo data, no server needed).
  static const apiBase = String.fromEnvironment('API_BASE', defaultValue: '');
  static bool get demoMode => apiBase.isEmpty;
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
