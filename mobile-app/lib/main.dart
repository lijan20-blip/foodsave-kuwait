import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/i18n.dart';
import 'core/theme.dart';
import 'screens/assistant.dart';
import 'screens/auth.dart';
import 'screens/explore.dart';
import 'screens/home.dart';
import 'screens/orders.dart';
import 'screens/profile.dart';
import 'state/providers.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  FlutterError.onError = (details) => FlutterError.presentError(details);
  ErrorWidget.builder = (details) => const Material(
        child: Center(child: Padding(padding: EdgeInsets.all(24), child: Text('Something went wrong on this screen.'))),
      );
  runApp(const ProviderScope(child: FoodSaveApp()));
}

class FoodSaveApp extends ConsumerStatefulWidget {
  const FoodSaveApp({super.key});

  @override
  ConsumerState<FoodSaveApp> createState() => _FoodSaveAppState();
}

class _FoodSaveAppState extends ConsumerState<FoodSaveApp> {
  bool _ready = false;

  @override
  void initState() {
    super.initState();
    ref.read(settingsProvider.notifier).load().whenComplete(() => setState(() => _ready = true));
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(settingsProvider);
    return MaterialApp(
      title: 'FoodSave Kuwait',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light, s.lang),
      darkTheme: buildTheme(Brightness.dark, s.lang),
      themeMode: s.themeMode,
      locale: Locale(s.lang),
      supportedLocales: const [Locale('en'), Locale('ar')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: !_ready
          ? const SplashScreen()
          : !s.onboarded
              ? const OnboardingScreen()
              : const MainShell(),
    );
  }
}

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(
        backgroundColor: Brand.forest,
        body: Center(child: Icon(Icons.eco_rounded, color: Brand.mint, size: 72)),
      );
}

/// Bottom navigation: Home | Explore Map | Orders | Favorites | Profile, plus the FoodSave AI button.
class MainShell extends ConsumerStatefulWidget {
  const MainShell({super.key});

  @override
  ConsumerState<MainShell> createState() => _MainShellState();
}

class _MainShellState extends ConsumerState<MainShell> {
  int _index = 0;
  final Set<int> _visited = {0};

  static const _pages = [HomeScreen(), ExploreScreen(), OrdersScreen(), FavoritesScreen(), ProfileScreen()];

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(settingsProvider).lang;
    return Scaffold(
      // Tabs are built only after they are first opened (faster start, no heavy map at launch).
      body: IndexedStack(index: _index, children: [
        for (var i = 0; i < _pages.length; i++) _visited.contains(i) ? _pages[i] : const SizedBox.shrink(),
      ]),
      floatingActionButton: FloatingActionButton(
        backgroundColor: Brand.forest,
        foregroundColor: Colors.white,
        tooltip: tr(lang, 'assistant'),
        onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const AssistantScreen())),
        child: const Icon(Icons.auto_awesome),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() {
          _index = i;
          _visited.add(i);
        }),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home), label: tr(lang, 'home')),
          NavigationDestination(icon: const Icon(Icons.map_outlined), selectedIcon: const Icon(Icons.map), label: tr(lang, 'explore')),
          NavigationDestination(icon: const Icon(Icons.shopping_bag_outlined), selectedIcon: const Icon(Icons.shopping_bag), label: tr(lang, 'orders')),
          NavigationDestination(icon: const Icon(Icons.favorite_border), selectedIcon: const Icon(Icons.favorite), label: tr(lang, 'favorites')),
          NavigationDestination(icon: const Icon(Icons.person_outline), selectedIcon: const Icon(Icons.person), label: tr(lang, 'profile')),
        ],
      ),
    );
  }
}
