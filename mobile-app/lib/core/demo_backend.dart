import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart' show rootBundle;

import 'api_client.dart';

/// Offline demo backend used when the app is built without an API_BASE.
/// It mirrors the real API's JSON shapes using bundled demo data (fictional merchants),
/// so the whole customer journey works on a phone with no server.
class DemoBackend {
  Map<String, dynamic>? _data;
  final _rnd = Random();
  late List<Map<String, dynamic>> _listings;
  Map<String, dynamic>? _user;
  final List<Map<String, dynamic>> _cart = []; // {listing_id, quantity}
  final List<Map<String, dynamic>> _orders = [];
  final Set<int> _favs = {};
  final List<Map<String, dynamic>> _notes = [];
  int _seq = 1;

  Future<void> _ensure() async {
    if (_data != null) return;
    _data = jsonDecode(await rootBundle.loadString('assets/demo/demo.json')) as Map<String, dynamic>;
    final shift = DateTime.now().millisecondsSinceEpoch - (_data!['exported_at_ms'] as int);
    _listings = (_data!['listings'] as List).cast<Map<String, dynamic>>().map((l) {
      final m = Map<String, dynamic>.from(l);
      for (final k in ['pickup_start', 'pickup_end', 'safe_until']) {
        final t = DateTime.parse(m[k] as String).add(Duration(milliseconds: shift));
        m[k] = t.toUtc().toIso8601String();
      }
      return m;
    }).toList();
  }

  Never _err(int status, String code, String message) => throw ApiException(status, code, message);

  Map<String, dynamic> _money(int fils) =>
      {'fils': fils, 'kwd': (fils / 1000).toStringAsFixed(3), 'display': 'KWD ${(fils / 1000).toStringAsFixed(3)}'};

  double _dist(double a, double b, double c, double d) {
    double r(double x) => x * pi / 180;
    final h = pow(sin(r(c - a) / 2), 2) + cos(r(a)) * cos(r(c)) * pow(sin(r(d - b) / 2), 2);
    return 2 * 6371 * asin(sqrt(h));
  }

  List<Map<String, dynamic>> _live(double lat, double lng) {
    final now = DateTime.now();
    return _listings
        .where((l) => DateTime.parse(l['pickup_end'] as String).isAfter(now) && (l['quantity_available'] as int) > 0)
        .map((l) {
      final b = l['branch'] as Map;
      return {
        ...l,
        'distance_km': double.parse(_dist(lat, lng, (b['lat'] as num).toDouble(), (b['lng'] as num).toDouble()).toStringAsFixed(2)),
        'purchasable': true,
      };
    }).toList();
  }

  Map<String, dynamic> _byId(int id) =>
      _listings.firstWhere((l) => l['id'] == id, orElse: () => _err(404, 'not_found', 'Listing not found'));

  void _need() {
    if (_user == null) _err(401, 'unauthenticated', 'Authentication required');
  }

  void _note(String kind, String en, String ar, String ben, String bar, [Map<String, dynamic>? data]) =>
      _notes.insert(0, {
        'id': _seq++, 'kind': kind, 'title_en': en, 'title_ar': ar, 'body_en': ben, 'body_ar': bar,
        'data': data ?? {}, 'read': false, 'created_at': DateTime.now().toUtc().toIso8601String(),
      });

  Map<String, dynamic> _cartOut() {
    var sub = 0, orig = 0, count = 0;
    final items = <Map<String, dynamic>>[];
    for (var i = 0; i < _cart.length; i++) {
      final l = _byId(_cart[i]['listing_id'] as int);
      final q = _cart[i]['quantity'] as int;
      sub += ((l['price'] as Map)['fils'] as int) * q;
      orig += ((l['original_price'] as Map)['fils'] as int) * q;
      count += q;
      items.add({'id': i + 1, 'quantity': q, 'listing': {...l, 'purchasable': true}, 'available': true,
        'line_total': _money(((l['price'] as Map)['fils'] as int) * q)});
    }
    return {'items': items, 'subtotal': _money(sub), 'savings': _money(orig - sub),
      'merchant': items.isEmpty ? null : (items.first['listing'] as Map)['merchant'], 'count': count};
  }

  Future<Map<String, dynamic>> handle(String method, String path, Map<String, dynamic>? query, Map<String, dynamic>? body) async {
    await _ensure();
    await Future<void>.delayed(const Duration(milliseconds: 150));
    final q = query ?? {};
    final b = body ?? {};
    final lat = double.tryParse('${q['lat'] ?? ''}') ?? 29.3375;
    final lng = double.tryParse('${q['lng'] ?? ''}') ?? 48.0013;
    RegExpMatch? m;

    if (path == '/home') {
      final live = _live(lat, lng);
      final ids = {for (final l in live) l['id']: l};
      final secs = <Map<String, dynamic>>[];
      for (final s in (_data!['home']['sections'] as List).cast<Map<String, dynamic>>()) {
        final items = (s['items'] as List).map((i) => ids[(i as Map)['id']]).whereType<Map<String, dynamic>>().toList();
        if (s['key'] == 'nearby') items.sort((a, c) => (a['distance_km'] as double).compareTo(c['distance_km'] as double));
        if (items.isNotEmpty) secs.add({...s, 'items': items});
      }
      return {...(_data!['home'] as Map<String, dynamic>), 'sections': secs, 'impact': _data!['impact'], 'active_offers': live.length};
    }
    if (path == '/meta') return _data!['meta'] as Map<String, dynamic>;
    if (path == '/listings') {
      var r = _live(lat, lng);
      final text = '${q['q'] ?? ''}'.toLowerCase();
      if (text.isNotEmpty) {
        r = r.where((l) => '${l['title_en']} ${l['title_ar']} ${(l['merchant'] as Map)['name_en']}'.toLowerCase().contains(text)).toList();
      }
      if (q['category'] != null && '${q['category']}'.isNotEmpty) {
        r = r.where((l) => (l['category'] as Map)['slug'] == q['category']).toList();
      }
      if (q['dietary'] != null && '${q['dietary']}'.isNotEmpty) {
        r = r.where((l) => (l['dietary'] as List).contains(q['dietary'])).toList();
      }
      final radius = double.tryParse('${q['radius_km'] ?? ''}');
      if (radius != null) r = r.where((l) => (l['distance_km'] as double) <= radius).toList();
      r.sort((a, c) => (a['distance_km'] as double).compareTo(c['distance_km'] as double));
      return {'data': r, 'meta': {'total': r.length, 'page': 1, 'per_page': 100, 'last_page': 1}};
    }
    if ((m = RegExp(r'^/listings/(\d+)$').firstMatch(path)) != null) {
      final id = int.parse(m!.group(1)!);
      return _live(lat, lng).firstWhere((l) => l['id'] == id, orElse: () => {..._byId(id), 'purchasable': false});
    }
    if (path == '/auth/otp/request') {
      final digits = '${b['phone']}'.replaceAll(RegExp(r'\D'), '').replaceFirst(RegExp(r'^965'), '');
      if (!RegExp(r'^[4569]\d{7}$').hasMatch(digits)) {
        _err(422, 'invalid_phone', 'Enter a valid Kuwait mobile number (+965 XXXXXXXX).');
      }
      return {'phone': '+965$digits', 'expires_in': 300, 'dev_code': '123456'};
    }
    if (path == '/auth/otp/verify') {
      if (b['code'] != '123456') _err(400, 'otp_invalid', 'Incorrect code. (Demo code: 123456)');
      _user = {'id': 1, 'name': b['name'] ?? 'Demo Rescuer', 'phone': b['phone'], 'role': 'customer'};
      _note('welcome', 'Welcome to FoodSave Kuwait! 🌱', 'مرحباً بك في فود سيف الكويت! 🌱',
          'Rescue your first meal today and earn 10 points per item.', 'أنقذ أول وجبة اليوم واحصل على ١٠ نقاط لكل منتج.');
      return {'token': 'demo-token', 'is_new_user': true, 'user': _user};
    }
    if (path == '/auth/me' && method == 'GET') {
      _need();
      return {..._user!, 'rewards': {'points': 120, 'level': {'en': 'Green Hero', 'ar': 'البطل الأخضر', 'min': 100},
        'next_level': {'en': 'Sustainability Champion', 'ar': 'بطل الاستدامة', 'min': 400, 'points_needed': 280}, 'badges': []}};
    }
    if (path == '/auth/me' && method == 'DELETE') {
      _user = null;
      return {};
    }
    if (path == '/auth/logout') {
      _user = null;
      return {};
    }
    if (path == '/me/impact') {
      _need();
      return {'meals_rescued': 7, 'food_saved_kg': 4.6, 'co2e_avoided_kg': 11.5, 'money_saved': _money(15250)};
    }
    if (path == '/favorites' && method == 'GET') {
      _need();
      return {'merchants': [], 'listings': _live(lat, lng).where((l) => _favs.contains(l['id'])).toList()};
    }
    if (path == '/favorites' && method == 'POST') {
      _favs.add(b['listing_id'] as int);
      return {'favorited': true};
    }
    if (path == '/cart' && method == 'GET') {
      _need();
      return _cartOut();
    }
    if (path == '/cart/items') {
      _need();
      final l = _byId(b['listing_id'] as int);
      if (_cart.isNotEmpty && (_byId(_cart.first['listing_id'] as int)['merchant'] as Map)['id'] != (l['merchant'] as Map)['id']) {
        if (b['replace_cart'] != true) _err(409, 'cart_merchant_conflict', 'Replace cart?');
        _cart.clear();
      }
      final existing = _cart.where((c) => c['listing_id'] == l['id']).toList();
      final qty = (existing.isEmpty ? 0 : existing.first['quantity'] as int) + ((b['quantity'] ?? 1) as int);
      if (qty > (l['quantity_available'] as int)) _err(409, 'insufficient_quantity', 'Only ${l['quantity_available']} left.');
      if (existing.isEmpty) {
        _cart.add({'listing_id': l['id'], 'quantity': qty});
      } else {
        existing.first['quantity'] = qty;
      }
      return _cartOut();
    }
    if ((m = RegExp(r'^/cart/items/(\d+)$').firstMatch(path)) != null) {
      final i = int.parse(m!.group(1)!) - 1;
      final qty = int.tryParse('${q['quantity']}') ?? 0;
      if (qty == 0) {
        _cart.removeAt(i);
      } else {
        _cart[i]['quantity'] = qty;
      }
      return _cartOut();
    }
    if (path == '/checkout') {
      _need();
      if (_cart.isEmpty) _err(422, 'cart_empty', 'Your cart is empty.');
      final c = _cartOut();
      var disc = 0;
      final coupon = '${b['coupon_code'] ?? ''}'.toUpperCase();
      if (coupon.isNotEmpty) {
        if (coupon != 'RESCUE10') _err(422, 'coupon_invalid', 'This promo code is not valid.');
        disc = min(1000, ((c['subtotal'] as Map)['fils'] as int) ~/ 10);
      }
      final first = (c['items'] as List).first['listing'] as Map<String, dynamic>;
      final sub = (c['subtotal'] as Map)['fils'] as int;
      final cash = b['payment_method'] == 'cash';
      final order = <String, dynamic>{
        'id': _seq++,
        'code': 'FS-${(_rnd.nextInt(900000) + 100000)}',
        'status': cash ? 'confirmed' : 'pending_payment',
        'payment_method': b['payment_method'],
        'merchant': first['merchant'],
        'branch': first['branch'],
        'items': [
          for (final i in (c['items'] as List).cast<Map>())
            {'listing_id': (i['listing'] as Map)['id'], 'title_en': (i['listing'] as Map)['title_en'],
              'title_ar': (i['listing'] as Map)['title_ar'], 'quantity': i['quantity'], 'unit_price': (i['listing'] as Map)['price']}
        ],
        'subtotal': _money(sub), 'discount': _money(disc), 'total': _money(sub - disc),
        'savings': _money(((c['savings'] as Map)['fils'] as int) + disc),
        'pickup_deadline': first['pickup_end'],
        'pickup': {'pin': '${_rnd.nextInt(900000) + 100000}', 'qr_payload': 'FOODSAVE:DEMO:${_rnd.nextInt(1 << 31)}'},
      };
      for (final ci in _cart) {
        final l = _byId(ci['listing_id'] as int);
        l['quantity_available'] = (l['quantity_available'] as int) - (ci['quantity'] as int);
      }
      _cart.clear();
      _orders.insert(0, order);
      return {'order': order, 'payment': cash ? null : {'provider': 'mock', 'provider_ref': 'DEMO-${order['id']}', 'status': 'initiated'}};
    }
    if (path == '/orders') {
      _need();
      return {'data': _orders};
    }
    if ((m = RegExp(r'^/orders/(\d+)$').firstMatch(path)) != null) {
      return _orders.firstWhere((o) => o['id'] == int.parse(m!.group(1)!), orElse: () => _err(404, 'not_found', 'Order not found'));
    }
    if ((m = RegExp(r'^/orders/(\d+)/cancel$').firstMatch(path)) != null) {
      final o = _orders.firstWhere((o) => o['id'] == int.parse(m!.group(1)!));
      o['status'] = o['status'] == 'paid' ? 'refunded' : 'cancelled';
      return o;
    }
    if (path == '/notifications') {
      _need();
      return {'unread': _notes.where((n) => n['read'] == false).length, 'data': _notes};
    }
    if (path == '/notifications/read-all') {
      for (final n in _notes) {
        n['read'] = true;
      }
      return {'unread': 0};
    }
    if (path == '/ai/assistant') return _assistant('${b['message'] ?? ''}', lat, lng);
    _err(404, 'not_found', 'Not available in demo mode');
  }

  /// Simulated provider callback after the KNET sheet.
  Future<void> completePayment(String ref, bool approve) async {
    final id = int.parse(ref.replaceFirst('DEMO-', ''));
    final o = _orders.firstWhere((o) => o['id'] == id);
    o['status'] = approve ? 'paid' : 'cancelled';
    if (approve) {
      _note('order_confirmed', 'Order confirmed', 'تم تأكيد الطلب', 'Order ${o['code']} is confirmed. Show your QR code at pickup.',
          'تم تأكيد الطلب ${o['code']}. اعرض رمز QR عند الاستلام.', {'order_id': id});
    }
  }

  Map<String, dynamic> _assistant(String msg, double lat, double lng) {
    final ar = RegExp(r'[؀-ۿ]').hasMatch(msg);
    final t = msg.toLowerCase().replaceAllMapped(RegExp('[٠-٩]'), (x) => '${'٠١٢٣٤٥٦٧٨٩'.indexOf(x.group(0)!)}');
    var r = _live(lat, lng);
    const cats = {
      'bakery': ['bakery', 'bread', 'pastr', 'croissant', 'مخبز', 'خبز', 'مخبوزات'],
      'desserts': ['dessert', 'cake', 'sweet', 'kunafa', 'حلويات', 'كيك'],
      'pizza': ['pizza', 'بيتزا'],
      'shawarma_grills': ['shawarma', 'grill', 'شاورما', 'مشاوي'],
      'rice_machboos': ['machboos', 'rice', 'مجبوس'],
      'fast_food': ['burger', 'chicken', 'برجر', 'دجاج'],
      'produce': ['fruit', 'veg', 'فواكه', 'خضار'],
      'grocery': ['grocery', 'supermarket', 'بقالة'],
    };
    for (final e in cats.entries) {
      if (e.value.any(t.contains)) {
        r = r.where((l) => (l['category'] as Map)['slug'] == e.key).toList();
        break;
      }
    }
    final price = RegExp(r'(?:under|below|less than|أقل من|تحت)\s*(?:kwd|kd|د\.?ك)?\s*(\d+(?:\.\d+)?)').firstMatch(t) ??
        RegExp(r'(\d+(?:\.\d+)?)\s*(?:kwd|kd|د\.?ك|دينار)').firstMatch(t);
    if (price != null) {
      final max = (double.parse(price.group(1)!) * 1000).round();
      r = r.where((l) => ((l['price'] as Map)['fils'] as int) <= max).toList();
    }
    if (t.contains('vegetarian') || t.contains('نباتي')) r = r.where((l) => (l['dietary'] as List).contains('vegetarian')).toList();
    if (t.contains('family') || t.contains('عائلي')) r = r.where((l) => l['type'] == 'family_meal').toList();
    r.sort((a, c) => (a['distance_km'] as double).compareTo(c['distance_km'] as double));
    String reply;
    if (r.isEmpty) {
      reply = ar ? 'لم أجد عروضاً متاحة تطابق طلبك الآن.' : "I couldn't find available offers matching that right now.";
    } else {
      final lines = r.take(4).map((x) => ar
          ? '• ${x['title_ar']} — ${(x['merchant'] as Map)['name_ar']}: ${(x['price'] as Map)['kwd']} د.ك (خصم ${x['discount_percent']}٪)'
          : '• ${x['title_en']} — ${(x['merchant'] as Map)['name_en']}: KWD ${(x['price'] as Map)['kwd']} (${x['discount_percent']}% off)');
      reply = '${ar ? 'وجدت ${r.length} عرضاً متاحاً. أفضلها:' : 'I found ${r.length} live offers. Top picks:'}\n${lines.join('\n')}';
    }
    return {
      'reply': reply,
      'engine': 'rules',
      'results': [
        for (final x in r.take(5))
          {'id': x['id'], 'title_en': x['title_en'], 'title_ar': x['title_ar'], 'price': x['price'],
            'discount_percent': x['discount_percent'], 'image_url': x['image_url']}
      ],
    };
  }
}
