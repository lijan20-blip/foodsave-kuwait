import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:google_maps_flutter/google_maps_flutter.dart';

import '../core/config.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';
import '../widgets/kuwait_map.dart';
import 'listing_detail.dart';

/// Live map (Google Maps) + list view of rescue offers across all six governorates.
class ExploreScreen extends ConsumerStatefulWidget {
  const ExploreScreen({super.key});

  @override
  ConsumerState<ExploreScreen> createState() => _ExploreScreenState();
}

class _ExploreScreenState extends ConsumerState<ExploreScreen> {
  bool _map = true;
  double _radius = 15;
  String? _category;
  String? _diet;
  Listing? _selected;

  Future<void> _locate() async {
    // Location is requested only when the user taps "my location"; manual area selection always works.
    var perm = await Geolocator.checkPermission();
    if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
    if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) return;
    final p = await Geolocator.getCurrentPosition();
    if (p.latitude < 28.4 || p.latitude > 30.2 || p.longitude < 46.5 || p.longitude > 48.6) return; // outside Kuwait
    ref.read(settingsProvider.notifier).setLocation(p.latitude, p.longitude, 'Current location');
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(settingsProvider);
    final lang = s.lang;
    final query = ListingQuery(radiusKm: _radius, category: _category, dietary: _diet);
    final listings = ref.watch(listingsProvider(query));
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(lang, 'explore')),
        actions: [
          IconButton(onPressed: _locate, icon: const Icon(Icons.my_location)),
          SegmentedButton<bool>(
            segments: const [
              ButtonSegment(value: true, icon: Icon(Icons.map_outlined)),
              ButtonSegment(value: false, icon: Icon(Icons.view_list)),
            ],
            selected: {_map},
            onSelectionChanged: (v) => setState(() => _map = v.first),
          ),
          const SizedBox(width: 12),
        ],
      ),
      body: Column(children: [
        SizedBox(
          height: 48,
          child: ListView(scrollDirection: Axis.horizontal, padding: const EdgeInsets.symmetric(horizontal: 14), children: [
            for (final c in const [null, 'bakery', 'rice_machboos', 'fast_food', 'shawarma_grills', 'pizza', 'desserts', 'produce', 'grocery'])
              Padding(
                padding: const EdgeInsetsDirectional.only(end: 8),
                child: ChoiceChip(
                  label: Text(c == null ? (lang == 'ar' ? 'الكل' : 'All') : c.replaceAll('_', ' ')),
                  selected: _category == c,
                  onSelected: (_) => setState(() => _category = c),
                ),
              ),
            for (final d in const ['vegetarian', 'vegan'])
              Padding(
                padding: const EdgeInsetsDirectional.only(end: 8),
                child: FilterChip(label: Text('🌿 $d'), selected: _diet == d, onSelected: (v) => setState(() => _diet = v ? d : null)),
              ),
          ]),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 18),
          child: Row(children: [
            Text(lang == 'ar' ? 'المسافة' : 'Radius'),
            Expanded(child: Slider(value: _radius, min: 1, max: 60, divisions: 59, label: '${_radius.round()} km',
                onChanged: (v) => setState(() => _radius = v))),
            Text('${_radius.round()} km'),
          ]),
        ),
        Expanded(
          child: listings.when(
            loading: () => const SkeletonList(),
            error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
            data: (items) => items.isEmpty
                ? EmptyState(emoji: '🔍', title: lang == 'ar' ? 'لا توجد نتائج' : 'Nothing matches yet')
                : _map
                    ? Stack(children: [
                        if (!AppConfig.mapsEnabled)
                          Positioned.fill(
                            child: KuwaitMap(
                              listings: items, lang: lang, userLat: s.lat, userLng: s.lng,
                              onSelect: (l) => setState(() => _selected = l),
                            ),
                          )
                        else
                        GoogleMap(
                          initialCameraPosition: CameraPosition(target: LatLng(s.lat, s.lng), zoom: 11.5),
                          myLocationButtonEnabled: false,
                          markers: {
                            for (final l in items)
                              Marker(
                                markerId: MarkerId('${l.id}'),
                                position: LatLng(l.branch.lat, l.branch.lng),
                                icon: BitmapDescriptor.defaultMarkerWithHue(BitmapDescriptor.hueGreen),
                                infoWindow: InfoWindow(title: l.merchant.name.of(lang), snippet: kwd(lang, l.price.kwd)),
                                onTap: () => setState(() => _selected = l),
                              ),
                          },
                        ),
                        if (_selected != null)
                          PositionedDirectional(
                            start: 12, end: 12, bottom: 12,
                            child: Card(
                              child: ListTile(
                                contentPadding: const EdgeInsets.all(10),
                                leading: FoodImage(_selected!.imageUrl, width: 60, height: 60, radius: 12),
                                title: Text(_selected!.title.of(lang), maxLines: 1, overflow: TextOverflow.ellipsis),
                                subtitle: Text('${_selected!.merchant.name.of(lang)} · ${kwd(lang, _selected!.price.kwd)}'),
                                trailing: const Icon(Icons.chevron_right, color: Brand.emerald),
                                onTap: () => Navigator.push(context,
                                    MaterialPageRoute(builder: (_) => ListingDetailScreen(id: _selected!.id))),
                              ),
                            ),
                          ),
                      ])
                    : _ListBody(items: items, lang: lang),
          ),
        ),
      ]),
    );
  }
}

class _ListBody extends StatelessWidget {
  const _ListBody({required this.items, required this.lang});
  final List<Listing> items;
  final String lang;

  @override
  Widget build(BuildContext context) => ListView.separated(
        padding: const EdgeInsets.fromLTRB(18, 8, 18, 100),
        itemCount: items.length,
        separatorBuilder: (_, __) => const SizedBox(height: 14),
        itemBuilder: (_, i) => FoodCard(
          listing: items[i],
          lang: lang,
          width: null,
          onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ListingDetailScreen(id: items[i].id))),
        ),
      );
}

/// Reusable search-results list (used by search and category pages).
class ExploreList extends ConsumerWidget {
  const ExploreList({super.key, required this.query});
  final ListingQuery query;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = ref.watch(settingsProvider).lang;
    return ref.watch(listingsProvider(query)).when(
          loading: () => const SkeletonList(),
          error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
          data: (items) => items.isEmpty
              ? EmptyState(emoji: '🔍', title: lang == 'ar' ? 'لا توجد نتائج' : 'Nothing matches yet')
              : _ListBody(items: items, lang: lang),
        );
  }
}
