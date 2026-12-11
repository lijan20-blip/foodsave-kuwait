import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/api_client.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';
import 'auth.dart';
import 'checkout.dart';

class ListingDetailScreen extends ConsumerStatefulWidget {
  const ListingDetailScreen({super.key, required this.id});
  final int id;

  @override
  ConsumerState<ListingDetailScreen> createState() => _ListingDetailScreenState();
}

class _ListingDetailScreenState extends ConsumerState<ListingDetailScreen> {
  int _qty = 1;
  bool _busy = false;

  Future<void> _reserve(Listing l) async {
    if (!await requireLogin(context, ref)) return;
    setState(() => _busy = true);
    final api = ref.read(apiProvider);
    try {
      try {
        await api.post('/cart/items', {'listing_id': l.id, 'quantity': _qty});
      } on ApiException catch (e) {
        if (e.code != 'cart_merchant_conflict' || !mounted) rethrow;
        final replace = await showDialog<bool>(
          context: context,
          builder: (c) => AlertDialog(
            content: Text(ref.read(settingsProvider).lang == 'ar'
                ? 'سلتك تحتوي على منتجات من تاجر آخر. هل تريد استبدالها؟'
                : 'Your cart has items from another merchant. Replace them?'),
            actions: [
              TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
              FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Replace')),
            ],
          ),
        );
        if (replace != true) return;
        await api.post('/cart/items', {'listing_id': l.id, 'quantity': _qty, 'replace_cart': true});
      }
      if (mounted) Navigator.push(context, MaterialPageRoute(builder: (_) => const CartScreen()));
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(settingsProvider).lang;
    return ref.watch(listingProvider(widget.id)).when(
          loading: () => const Scaffold(body: SkeletonList()),
          error: (e, _) => Scaffold(appBar: AppBar(), body: EmptyState(emoji: '⚠️', title: e.toString())),
          data: (l) => Scaffold(
            body: CustomScrollView(slivers: [
              SliverAppBar(
                expandedHeight: 300,
                pinned: true,
                backgroundColor: Brand.forest,
                foregroundColor: Colors.white,
                flexibleSpace: FlexibleSpaceBar(background: FoodImage(l.imageUrl)),
              ),
              SliverPadding(
                padding: const EdgeInsets.all(18),
                sliver: SliverList.list(children: [
                  Text(l.title.of(lang), style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 6),
                  Text('${l.merchant.name.of(lang)} · ★ ${l.merchant.rating.toStringAsFixed(1)} (${l.merchant.ratingCount})',
                      style: const TextStyle(color: Brand.muted)),
                  if (l.isDemo)
                    Container(
                      margin: const EdgeInsets.only(top: 10),
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(color: const Color(0xFFFEF3C7), borderRadius: BorderRadius.circular(10)),
                      child: const Text('Demo merchant & listing', style: TextStyle(color: Color(0xFF92400E))),
                    ),
                  const SizedBox(height: 16),
                  Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                    Text(kwd(lang, l.price.kwd), style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w800, color: Brand.emerald)),
                    const SizedBox(width: 10),
                    Text(l.originalPrice.kwd, style: const TextStyle(decoration: TextDecoration.lineThrough, color: Brand.muted)),
                    const Spacer(),
                    Chip(label: Text('-${l.discountPercent}% ${tr(lang, 'off')}'), backgroundColor: Brand.orange,
                        labelStyle: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800)),
                  ]),
                  Text('${tr(lang, 'youSave')} ${kwd(lang, l.savings.kwd)} · ${tr(lang, 'endsIn')} ${fmtLeft(lang, l.timeLeft)}',
                      style: const TextStyle(color: Brand.emerald, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 12),
                  Text(l.description.of(lang), style: const TextStyle(height: 1.5, color: Brand.muted)),
                  const Divider(height: 28),
                  _row(Icons.schedule, tr(lang, 'pickup'),
                      '${TimeOfDay.fromDateTime(l.pickupStart).format(context)} – ${TimeOfDay.fromDateTime(l.pickupEnd).format(context)}'),
                  _row(Icons.place_outlined, l.branch.name.of(lang),
                      '${l.branch.area.of(lang)}, ${l.branch.governorate.of(lang)}${l.distanceKm != null ? ' · ${l.distanceKm} km' : ''}',
                      trailing: TextButton.icon(
                        icon: const Icon(Icons.directions),
                        label: Text(tr(lang, 'directions')),
                        onPressed: () => launchUrl(
                            Uri.parse('https://www.google.com/maps/dir/?api=1&destination=${l.branch.lat},${l.branch.lng}'),
                            mode: LaunchMode.externalApplication),
                      )),
                  _row(Icons.health_and_safety_outlined, tr(lang, 'allergens'),
                      l.allergens.isEmpty ? tr(lang, 'noAllergens') : l.allergens.join(', ')),
                  _row(Icons.eco_outlined, tr(lang, 'dietary'), l.dietary.isEmpty ? '—' : l.dietary.join(', ')),
                  _row(Icons.thermostat, tr(lang, 'storage'), '${l.storage} ${l.storageInstructions}'),
                  Container(
                    margin: const EdgeInsets.only(top: 12),
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(color: Brand.mint, borderRadius: BorderRadius.circular(16)),
                    child: Text(tr(lang, 'safetyNote'), style: const TextStyle(color: Brand.forest, height: 1.45)),
                  ),
                  const SizedBox(height: 120),
                ]),
              ),
            ]),
            bottomNavigationBar: SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(18, 8, 18, 12),
                child: Row(children: [
                  IconButton.filledTonal(
                      onPressed: () => setState(() => _qty = (_qty - 1).clamp(1, l.quantityAvailable)), icon: const Icon(Icons.remove)),
                  Padding(padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: Text('$_qty', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800))),
                  IconButton.filledTonal(
                      onPressed: () => setState(() => _qty = (_qty + 1).clamp(1, l.quantityAvailable)), icon: const Icon(Icons.add)),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: !l.purchasable || _busy ? null : () => _reserve(l),
                      child: Text(l.purchasable
                          ? '${tr(lang, 'reserveNow')} · ${kwd(lang, Money(l.price.fils * _qty).kwd)}'
                          : tr(lang, 'soldOut')),
                    ),
                  ),
                ]),
              ),
            ),
          ),
        );
  }

  Widget _row(IconData icon, String title, String sub, {Widget? trailing}) => ListTile(
        contentPadding: EdgeInsets.zero,
        leading: CircleAvatar(backgroundColor: Brand.mint, foregroundColor: Brand.forest, child: Icon(icon)),
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Text(sub),
        trailing: trailing,
      );
}
