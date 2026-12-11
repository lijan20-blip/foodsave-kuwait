import 'package:flutter/material.dart';

import '../core/models.dart';
import '../core/theme.dart';

/// Key-free stylised map of Kuwait with price markers. Used when Google Maps is not configured.
/// Supports pinch-zoom and pan via InteractiveViewer; tap a marker to select an offer.
class KuwaitMap extends StatelessWidget {
  const KuwaitMap({super.key, required this.listings, required this.lang, required this.onSelect,
      required this.userLat, required this.userLng});
  final List<Listing> listings;
  final String lang;
  final ValueChanged<Listing> onSelect;
  final double userLat;
  final double userLng;

  static const _minLat = 28.5, _maxLat = 30.12, _minLng = 46.52, _maxLng = 48.5;
  static const _outline = [
    [30.1, 47.95], [30.0, 48.02], [29.96, 48.17], [29.86, 48.15], [29.73, 48.3], [29.6, 48.18], [29.55, 48.02],
    [29.48, 47.82], [29.43, 47.72], [29.37, 47.66], [29.35, 47.72], [29.33, 47.82], [29.34, 47.92], [29.37, 47.97],
    [29.39, 48.0], [29.37, 48.05], [29.33, 48.09], [29.27, 48.09], [29.18, 48.1], [29.08, 48.15], [28.92, 48.25],
    [28.75, 48.38], [28.53, 48.42], [28.53, 47.65], [28.55, 47.0], [28.98, 46.55], [29.1, 46.55], [29.4, 46.9],
    [29.72, 47.35], [29.97, 47.68],
  ];

  static Offset project(double lat, double lng, Size s) => Offset(
      (lng - _minLng) / (_maxLng - _minLng) * s.width, (_maxLat - lat) / (_maxLat - _minLat) * s.height);

  @override
  Widget build(BuildContext context) {
    // Group listings by branch so each shop gets one marker.
    final byBranch = <int, List<Listing>>{};
    for (final l in listings) {
      byBranch.putIfAbsent(l.branch.id, () => []).add(l);
    }
    return LayoutBuilder(builder: (context, c) {
      final size = Size(c.maxWidth, c.maxWidth * 1.0);
      final focus = project(userLat, userLng, size);
      const scale = 4.0;
      final controller = TransformationController(Matrix4.identity()
        ..translate(-(focus.dx * scale - c.maxWidth / 2), -(focus.dy * scale - c.maxHeight / 2))
        ..scale(scale));
      return ClipRect(
        child: Container(
          color: const Color(0xFFBFE3F2),
          child: InteractiveViewer(
            transformationController: controller,
            minScale: 1,
            maxScale: 14,
            constrained: false,
            boundaryMargin: const EdgeInsets.all(400),
            child: SizedBox(
              width: size.width,
              height: size.height,
              child: Stack(children: [
                Positioned.fill(child: CustomPaint(painter: _LandPainter(_outline))),
                Positioned(
                  left: focus.dx - 4,
                  top: focus.dy - 4,
                  child: Container(
                    width: 8, height: 8,
                    decoration: BoxDecoration(color: Colors.blue, shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 1.5)),
                  ),
                ),
                for (final group in byBranch.values)
                  Builder(builder: (_) {
                    final l = group.first;
                    final p = project(l.branch.lat, l.branch.lng, size);
                    final minPrice = group.map((e) => e.price.fils).reduce((a, b) => a < b ? a : b);
                    return Positioned(
                      left: p.dx - 18,
                      top: p.dy - 12,
                      child: GestureDetector(
                        onTap: () => onSelect(l),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 3, vertical: 1.5),
                          decoration: BoxDecoration(color: Brand.forest, borderRadius: BorderRadius.circular(5),
                              border: Border.all(color: Brand.lime, width: .6)),
                          child: Text((minPrice / 1000).toStringAsFixed(3),
                              style: const TextStyle(color: Colors.white, fontSize: 5.5, fontWeight: FontWeight.w800)),
                        ),
                      ),
                    );
                  }),
              ]),
            ),
          ),
        ),
      );
    });
  }

  /// Short label used under the map.
  static String hint(String lang) =>
      lang == 'ar' ? 'اضغط على السعر لعرض العرض · قرّب بإصبعين' : 'Tap a price to open the offer · pinch to zoom';
}
class _LandPainter extends CustomPainter {
  _LandPainter(this.outline);
  final List<List<double>> outline;

  @override
  void paint(Canvas canvas, Size size) {
    final path = Path();
    for (var i = 0; i < outline.length; i++) {
      final o = KuwaitMap.project(outline[i][0], outline[i][1], size);
      i == 0 ? path.moveTo(o.dx, o.dy) : path.lineTo(o.dx, o.dy);
    }
    path.close();
    canvas.drawPath(path, Paint()..color = const Color(0xFFF4F1E6));
    canvas.drawPath(path, Paint()
      ..color = const Color(0xFF9AD7B9)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1);
  }

  @override
  bool shouldRepaint(covariant _LandPainter old) => false;
}

