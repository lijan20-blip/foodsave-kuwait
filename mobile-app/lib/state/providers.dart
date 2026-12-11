import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/api_client.dart';
import '../core/config.dart';
import '../core/models.dart';

final apiProvider = Provider<ApiClient>((ref) => ApiClient());

/// App-wide settings: language, theme, location, sign-in state.
class AppSettings {
  const AppSettings({
    this.lang = 'en',
    this.themeMode = ThemeMode.light,
    this.lat = AppConfig.defaultLat,
    this.lng = AppConfig.defaultLng,
    this.areaLabel = 'Hawalli',
    this.signedIn = false,
    this.onboarded = false,
  });

  final String lang;
  final ThemeMode themeMode;
  final double lat;
  final double lng;
  final String areaLabel;
  final bool signedIn;
  final bool onboarded;

  AppSettings copyWith({String? lang, ThemeMode? themeMode, double? lat, double? lng, String? areaLabel,
          bool? signedIn, bool? onboarded}) =>
      AppSettings(
        lang: lang ?? this.lang,
        themeMode: themeMode ?? this.themeMode,
        lat: lat ?? this.lat,
        lng: lng ?? this.lng,
        areaLabel: areaLabel ?? this.areaLabel,
        signedIn: signedIn ?? this.signedIn,
        onboarded: onboarded ?? this.onboarded,
      );
}

class SettingsNotifier extends Notifier<AppSettings> {
  @override
  AppSettings build() => const AppSettings();

  Future<void> load() async {
    final p = await SharedPreferences.getInstance();
    final api = ref.read(apiProvider);
    await api.loadToken();
    state = state.copyWith(
      lang: p.getString('lang') ?? 'en',
      themeMode: (p.getBool('dark') ?? false) ? ThemeMode.dark : ThemeMode.light,
      onboarded: p.getBool('onboarded') ?? false,
      signedIn: api.isSignedIn,
    );
  }

  Future<void> setLang(String lang) async {
    (await SharedPreferences.getInstance()).setString('lang', lang);
    state = state.copyWith(lang: lang);
  }

  Future<void> toggleTheme() async {
    final dark = state.themeMode != ThemeMode.dark;
    (await SharedPreferences.getInstance()).setBool('dark', dark);
    state = state.copyWith(themeMode: dark ? ThemeMode.dark : ThemeMode.light);
  }

  Future<void> setOnboarded() async {
    (await SharedPreferences.getInstance()).setBool('onboarded', true);
    state = state.copyWith(onboarded: true);
  }

  void setLocation(double lat, double lng, String label) =>
      state = state.copyWith(lat: lat, lng: lng, areaLabel: label);

  void setSignedIn(bool v) => state = state.copyWith(signedIn: v);
}

final settingsProvider = NotifierProvider<SettingsNotifier, AppSettings>(SettingsNotifier.new);

final homeProvider = FutureProvider.autoDispose<Map<String, dynamic>>((ref) {
  final s = ref.watch(settingsProvider);
  return ref.read(apiProvider).get('/home', {'lat': s.lat, 'lng': s.lng});
});

class ListingQuery {
  const ListingQuery({this.category, this.q, this.radiusKm = 15, this.dietary});
  final String? category;
  final String? q;
  final double radiusKm;
  final String? dietary;

  @override
  bool operator ==(Object other) =>
      other is ListingQuery &&
      other.category == category &&
      other.q == q &&
      other.radiusKm == radiusKm &&
      other.dietary == dietary;

  @override
  int get hashCode => Object.hash(category, q, radiusKm, dietary);
}

final listingsProvider = FutureProvider.autoDispose.family<List<Listing>, ListingQuery>((ref, query) async {
  final s = ref.watch(settingsProvider);
  final r = await ref.read(apiProvider).get('/listings', {
    'lat': s.lat,
    'lng': s.lng,
    'radius_km': query.radiusKm,
    'category': query.category,
    'q': query.q,
    'dietary': query.dietary,
    'sort': 'distance',
    'per_page': 100,
  });
  return (r['data'] as List).map((e) => Listing.fromJson(e as Map<String, dynamic>)).toList();
});

final listingProvider = FutureProvider.autoDispose.family<Listing, int>((ref, id) async {
  final s = ref.watch(settingsProvider);
  return Listing.fromJson(await ref.read(apiProvider).get('/listings/$id', {'lat': s.lat, 'lng': s.lng}));
});

final ordersProvider = FutureProvider.autoDispose<List<Order>>((ref) async {
  final r = await ref.read(apiProvider).get('/orders');
  return (r['data'] as List).map((e) => Order.fromJson(e as Map<String, dynamic>)).toList();
});

final orderProvider = FutureProvider.autoDispose.family<Order, int>(
    (ref, id) async => Order.fromJson(await ref.read(apiProvider).get('/orders/$id')));

final cartProvider = FutureProvider.autoDispose<Map<String, dynamic>>((ref) => ref.read(apiProvider).get('/cart'));

final favoritesProvider = FutureProvider.autoDispose<List<Listing>>((ref) async {
  final r = await ref.read(apiProvider).get('/favorites');
  return (r['listings'] as List).map((e) => Listing.fromJson(e as Map<String, dynamic>)).toList();
});

final meProvider = FutureProvider.autoDispose<Map<String, dynamic>>((ref) => ref.read(apiProvider).get('/auth/me'));
final impactProvider =
    FutureProvider.autoDispose<Map<String, dynamic>>((ref) => ref.read(apiProvider).get('/me/impact'));
final notificationsProvider =
    FutureProvider.autoDispose<Map<String, dynamic>>((ref) => ref.read(apiProvider).get('/notifications'));
