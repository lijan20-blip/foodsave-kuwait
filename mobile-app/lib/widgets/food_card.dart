import 'dart:async';

import 'package:flutter/material.dart';

import '../core/config.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/theme.dart';

/// Image that loads from the API and falls back to the bundled illustration.
class FoodImage extends StatelessWidget {
  const FoodImage(this.path, {super.key, this.height, this.width, this.radius = 0});
  final String? path;
  final double? height;
  final double? width;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final bundled = AppConfig.bundledImage(path);
    final fallback = Container(height: height, width: width, color: Brand.mint,
        child: const Center(child: Icon(Icons.eco, color: Brand.emerald, size: 36)));
    final Widget img = bundled != null
        ? Image.asset(bundled, height: height, width: width, fit: BoxFit.cover)
        : Image.network(AppConfig.imageUrl(path), height: height, width: width, fit: BoxFit.cover,
            errorBuilder: (_, __, ___) => fallback);
    return ClipRRect(borderRadius: BorderRadius.circular(radius), child: img);
  }
}

/// Ticking "time left" label.
class CountdownText extends StatefulWidget {
  const CountdownText({super.key, required this.end, required this.lang, this.style});
  final DateTime end;
  final String lang;
  final TextStyle? style;

  @override
  State<CountdownText> createState() => _CountdownTextState();
}

class _CountdownTextState extends State<CountdownText> {
  late Timer _t;

  @override
  void initState() {
    super.initState();
    _t = Timer.periodic(const Duration(seconds: 30), (_) => setState(() {}));
  }

  @override
  void dispose() {
    _t.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) =>
      Text(fmtLeft(widget.lang, widget.end.difference(DateTime.now())), style: widget.style);
}

class FoodCard extends StatelessWidget {
  const FoodCard({super.key, required this.listing, required this.lang, required this.onTap, this.width = 262});
  final Listing listing;
  final String lang;
  final VoidCallback onTap;
  final double? width;

  @override
  Widget build(BuildContext context) {
    final l = listing;
    final urgent = l.timeLeft.inMinutes < 120;
    final theme = Theme.of(context);
    return SizedBox(
      width: width,
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Stack(children: [
              FoodImage(l.imageUrl, height: 150, width: double.infinity),
              PositionedDirectional(top: 10, start: 10, child: _badge('-${l.discountPercent}%', Brand.orange)),
              if (l.isFlash) PositionedDirectional(top: 10, start: 70, child: _badge('⚡ FLASH', Brand.red)),
              PositionedDirectional(
                bottom: 10,
                start: 10,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                      color: urgent ? Brand.red : Colors.black.withValues(alpha: .75),
                      borderRadius: BorderRadius.circular(10)),
                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                    const Icon(Icons.schedule, size: 14, color: Colors.white),
                    const SizedBox(width: 4),
                    CountdownText(end: l.pickupEnd, lang: lang,
                        style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 12)),
                  ]),
                ),
              ),
              PositionedDirectional(
                bottom: 10,
                end: 10,
                child: _badge('${l.quantityAvailable} ${tr(lang, 'left')}', Colors.white,
                    fg: l.quantityAvailable <= 3 ? Brand.red : Brand.ink),
              ),
            ]),
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 14, 14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(l.title.of(lang), maxLines: 1, overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                const SizedBox(height: 4),
                Row(children: [
                  Expanded(
                    child: Text(l.merchant.name.of(lang), maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.bodySmall?.copyWith(color: Brand.muted)),
                  ),
                  const Icon(Icons.star_rounded, size: 15, color: Brand.orange),
                  Text(l.merchant.rating.toStringAsFixed(1), style: theme.textTheme.bodySmall),
                ]),
                const SizedBox(height: 8),
                Wrap(spacing: 8, crossAxisAlignment: WrapCrossAlignment.end, children: [
                  Text(kwd(lang, l.price.kwd),
                      style: const TextStyle(color: Brand.emerald, fontWeight: FontWeight.w800, fontSize: 18)),
                  Text(l.originalPrice.kwd,
                      style: const TextStyle(color: Brand.muted, decoration: TextDecoration.lineThrough, fontSize: 12)),
                ]),
                const SizedBox(height: 8),
                Wrap(spacing: 5, runSpacing: 5, children: [
                  for (final d in l.dietary.where((d) => d != 'halal').take(2)) _tag(d.replaceAll('_', ' '), Brand.mint, Brand.forest),
                  for (final a in l.allergens.take(2)) _tag(a, const Color(0xFFFEF3C7), const Color(0xFF92400E)),
                ]),
                const SizedBox(height: 8),
                Row(children: [
                  const Icon(Icons.place_outlined, size: 14, color: Brand.muted),
                  Flexible(
                    child: Text(l.distanceKm != null ? ' ${l.distanceKm} km' : '', overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.bodySmall?.copyWith(color: Brand.muted)),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: onTap,
                    style: FilledButton.styleFrom(
                        backgroundColor: Brand.forest, minimumSize: const Size(0, 34),
                        padding: const EdgeInsets.symmetric(horizontal: 12)),
                    child: Text(tr(lang, 'reserve'), style: const TextStyle(fontSize: 13)),
                  ),
                ]),
              ]),
            ),
          ]),
        ),
      ),
    );
  }

  Widget _badge(String text, Color bg, {Color fg = Colors.white}) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(10)),
        child: Text(text, style: TextStyle(color: fg, fontWeight: FontWeight.w800, fontSize: 12)),
      );

  Widget _tag(String t, Color bg, Color fg) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(7)),
        child: Text(t, style: TextStyle(color: fg, fontSize: 11, fontWeight: FontWeight.w700)),
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.emoji, required this.title, this.action});
  final String emoji;
  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text(emoji, style: const TextStyle(fontSize: 52)),
            const SizedBox(height: 12),
            Text(title, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
            if (action != null) ...[const SizedBox(height: 16), action!],
          ]),
        ),
      );
}

class SkeletonList extends StatelessWidget {
  const SkeletonList({super.key});

  @override
  Widget build(BuildContext context) => ListView(
        padding: const EdgeInsets.all(18),
        children: List.generate(
            3,
            (i) => Container(
                  height: 180,
                  margin: const EdgeInsets.only(bottom: 14),
                  decoration: BoxDecoration(
                      color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: .5),
                      borderRadius: BorderRadius.circular(20)),
                )),
      );
}
