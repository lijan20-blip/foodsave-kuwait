import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/i18n.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';
import 'explore.dart';
import 'listing_detail.dart';
import 'profile.dart';

const _areas = [
  ('Hawalli', 'حولي', 29.3375, 48.0013), ('Salmiya', 'السالمية', 29.3339, 48.0761),
  ('Kuwait City', 'مدينة الكويت', 29.3697, 47.9783), ('Jabriya', 'الجابرية', 29.3216, 48.0233),
  ('Farwaniya', 'الفروانية', 29.2775, 47.9590), ('Fahaheel', 'الفحيحيل', 29.0825, 48.1300),
  ('Jahra', 'الجهراء', 29.3375, 47.6581), ('Sabah Al-Salem', 'صباح السالم', 29.2600, 48.0700),
];

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    final lang = s.lang;
    final home = ref.watch(homeProvider);
    String L(Map m, String base) => (lang == 'ar' ? m['${base}_ar'] : m['${base}_en']) as String? ?? '';

    return SafeArea(
      child: RefreshIndicator(
        onRefresh: () => ref.refresh(homeProvider.future),
        child: CustomScrollView(slivers: [
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(18, 12, 18, 6),
              child: Row(children: [
                Container(
                  width: 40, height: 40,
                  decoration: BoxDecoration(
                      gradient: const LinearGradient(colors: [Brand.emerald, Brand.forest]), borderRadius: BorderRadius.circular(13)),
                  child: const Icon(Icons.eco_rounded, color: Brand.mint),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(lang == 'ar' ? 'فود سيف الكويت' : 'FoodSave Kuwait',
                        style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
                    InkWell(
                      onTap: () => _pickArea(context, ref),
                      child: Row(children: [
                        const Icon(Icons.place, size: 14, color: Brand.emerald),
                        Text(' ${s.areaLabel} ▾', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                      ]),
                    ),
                  ]),
                ),
                IconButton.outlined(
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen())),
                  icon: const Icon(Icons.notifications_none),
                ),
              ]),
            ),
          ),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
              child: TextField(
                decoration: InputDecoration(prefixIcon: const Icon(Icons.search), hintText: tr(lang, 'search')),
                textInputAction: TextInputAction.search,
                onSubmitted: (q) => Navigator.push(context,
                    MaterialPageRoute(builder: (_) => Scaffold(appBar: AppBar(title: Text(q)), body: ExploreList(query: ListingQuery(q: q, radiusKm: 60))))),
              ),
            ),
          ),
          ...home.when<List<Widget>>(
            loading: () => [const SliverFillRemaining(child: SkeletonList())],
            error: (e, _) => [
              SliverFillRemaining(
                  child: EmptyState(emoji: '⚠️', title: e.toString(),
                      action: OutlinedButton(onPressed: () => ref.invalidate(homeProvider), child: Text(tr(lang, 'retry')))))
            ],
            data: (h) => [
              SliverToBoxAdapter(
                child: SizedBox(
                  height: 160,
                  child: ListView(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(horizontal: 18),
                    children: [
                      for (final p in (h['promotions'] as List).cast<Map>())
                        Container(
                          width: 320,
                          margin: const EdgeInsetsDirectional.only(end: 12),
                          padding: const EdgeInsets.all(20),
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(24),
                            gradient: const LinearGradient(colors: [Brand.forest, Brand.emerald]),
                          ),
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisAlignment: MainAxisAlignment.end, children: [
                            Text(L(p, 'title'), style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
                            Text(L(p, 'subtitle'), style: const TextStyle(color: Colors.white70)),
                          ]),
                        ),
                    ],
                  ),
                ),
              ),
              SliverToBoxAdapter(
                child: SizedBox(
                  height: 104,
                  child: ListView(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.fromLTRB(18, 14, 18, 0),
                    children: [
                      for (final c in (h['categories'] as List).cast<Map>())
                        InkWell(
                          onTap: () => Navigator.push(context, MaterialPageRoute(
                              builder: (_) => Scaffold(appBar: AppBar(title: Text(L(c, 'name'))),
                                  body: ExploreList(query: ListingQuery(category: c['slug'] as String, radiusKm: 60))))),
                          child: SizedBox(
                            width: 78,
                            child: Column(children: [
                              Container(
                                width: 60, height: 60,
                                decoration: BoxDecoration(color: Theme.of(context).colorScheme.surface, borderRadius: BorderRadius.circular(20)),
                                child: Center(child: Text(c['icon'] as String, style: const TextStyle(fontSize: 28))),
                              ),
                              const SizedBox(height: 4),
                              Text(L(c, 'name'), maxLines: 2, textAlign: TextAlign.center, style: const TextStyle(fontSize: 11)),
                            ]),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              for (final sec in (h['sections'] as List).cast<Map<String, dynamic>>()) ...[
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(18, 18, 18, 10),
                    child: Text(L(sec, 'title'), style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
                  ),
                ),
                SliverToBoxAdapter(
                  child: SizedBox(
                    height: 340,
                    child: ListView(
                      scrollDirection: Axis.horizontal,
                      padding: const EdgeInsets.symmetric(horizontal: 18),
                      children: [
                        for (final j in (sec['items'] as List).cast<Map<String, dynamic>>())
                          Padding(
                            padding: const EdgeInsetsDirectional.only(end: 14),
                            child: _card(context, Listing.fromJson(j), lang),
                          ),
                      ],
                    ),
                  ),
                ),
              ],
              SliverToBoxAdapter(child: _ImpactBanner(impact: (h['impact'] as Map).cast<String, dynamic>(), lang: lang)),
              const SliverToBoxAdapter(child: SizedBox(height: 90)),
            ],
          ),
        ]),
      ),
    );
  }

  Widget _card(BuildContext context, Listing l, String lang) => FoodCard(
        listing: l,
        lang: lang,
        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ListingDetailScreen(id: l.id))),
      );

  void _pickArea(BuildContext context, WidgetRef ref) {
    final lang = ref.read(settingsProvider).lang;
    showModalBottomSheet(
      context: context,
      showDragHandle: true,
      builder: (_) => ListView(shrinkWrap: true, children: [
        for (final a in _areas)
          ListTile(
            leading: const Icon(Icons.place_outlined),
            title: Text(lang == 'ar' ? a.$2 : a.$1),
            onTap: () {
              ref.read(settingsProvider.notifier).setLocation(a.$3, a.$4, lang == 'ar' ? a.$2 : a.$1);
              Navigator.pop(context);
            },
          ),
      ]),
    );
  }
}

class _ImpactBanner extends StatelessWidget {
  const _ImpactBanner({required this.impact, required this.lang});
  final Map<String, dynamic> impact;
  final String lang;

  @override
  Widget build(BuildContext context) {
    Widget stat(Object v, String label) => Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$v', style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
            Text(label, style: const TextStyle(color: Colors.white70, fontSize: 11.5)),
          ]),
        );
    return Container(
      margin: const EdgeInsets.all(18),
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        gradient: const RadialGradient(center: Alignment.topRight, radius: 1.6, colors: [Color(0xFF10B981), Brand.forest]),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(lang == 'ar' ? '🌱 أثر الإنقاذ في الكويت' : "🌱 Kuwait's rescue impact",
            style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
        const SizedBox(height: 14),
        Row(children: [
          stat(impact['meals_rescued'] ?? 0, tr(lang, 'meals')),
          stat(impact['food_saved_kg'] ?? 0, tr(lang, 'kg')),
          stat(impact['co2e_avoided_kg'] ?? 0, tr(lang, 'co2')),
        ]),
      ]),
    );
  }
}
