import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:foodsave_kuwait/core/api_client.dart';
import 'package:foodsave_kuwait/core/demo_backend.dart';
import 'package:foodsave_kuwait/core/i18n.dart';
import 'package:foodsave_kuwait/core/models.dart';
import 'package:foodsave_kuwait/widgets/food_card.dart';

Map<String, dynamic> _listingJson() => {
      'id': 1,
      'title_en': 'Bakery Surprise Bag',
      'title_ar': 'كيس مفاجآت المخبز',
      'description_en': '',
      'description_ar': '',
      'image_url': '/assets/food/bakery.jpg',
      'merchant': {'id': 1, 'name_en': 'Al Bahar Bakery (Demo)', 'name_ar': 'مخبز البحر', 'rating': 4.8, 'rating_count': 10},
      'branch': {
        'id': 1, 'name_en': 'Salmiya', 'name_ar': 'السالمية', 'lat': 29.33, 'lng': 48.07,
        'governorate': {'name_en': 'Hawalli', 'name_ar': 'حولي'}, 'area': {'name_en': 'Salmiya', 'name_ar': 'السالمية'},
      },
      'price': {'fils': 1500, 'kwd': '1.500'},
      'original_price': {'fils': 4500, 'kwd': '4.500'},
      'discount_percent': 67,
      'quantity_available': 3,
      'pickup_start': DateTime.now().toUtc().toIso8601String(),
      'pickup_end': DateTime.now().toUtc().add(const Duration(hours: 2)).toIso8601String(),
      'allergens': ['gluten'],
      'dietary': ['vegetarian', 'halal'],
      'storage': 'ambient',
      'purchasable': true,
    };

void main() {
  test('money formats KWD with three decimals', () {
    expect(const Money(1500).kwd, '1.500');
    expect(const Money(350).kwd, '0.350');
    expect(kwd('ar', '1.500'), '1.500 د.ك');
  });

  test('listing parses and computes savings', () {
    final l = Listing.fromJson(_listingJson());
    expect(l.savings.kwd, '3.000');
    expect(l.title.of('ar'), 'كيس مفاجآت المخبز');
  });

  testWidgets('food card renders in English and Arabic (RTL)', (tester) async {
    final l = Listing.fromJson(_listingJson());
    for (final lang in ['en', 'ar']) {
      await tester.pumpWidget(MaterialApp(
        home: Directionality(
          textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr,
          child: Scaffold(body: Center(child: FoodCard(listing: l, lang: lang, onTap: () {}))),
        ),
      ));
      expect(find.text('-67%'), findsOneWidget);
      expect(find.text(lang == 'ar' ? 'كيس مفاجآت المخبز' : 'Bakery Surprise Bag'), findsOneWidget);
      expect(find.text(kwd(lang, '1.500')), findsOneWidget);
    }
  });

  test('demo backend: sign in, reserve, pay, QR order', () async {
    TestWidgetsFlutterBinding.ensureInitialized();
    final d = DemoBackend();
    final home = await d.handle('GET', '/home', null, null);
    expect((home['sections'] as List).isNotEmpty, true);
    expect(() => d.handle('GET', '/cart', null, null), throwsA(isA<ApiException>()));
    await d.handle('POST', '/auth/otp/verify', null, {'phone': '+96555123456', 'code': '123456'});
    final listings = (await d.handle('GET', '/listings', null, null))['data'] as List;
    final id = (listings.first as Map)['id'] as int;
    await d.handle('POST', '/cart/items', null, {'listing_id': id, 'quantity': 1});
    final co = await d.handle('POST', '/checkout', null, {'payment_method': 'knet', 'coupon_code': 'RESCUE10'});
    final ref = (co['payment'] as Map)['provider_ref'] as String;
    await d.completePayment(ref, true);
    final order = await d.handle('GET', '/orders/${(co['order'] as Map)['id']}', null, null);
    expect(order['status'], 'paid');
    expect((order['pickup'] as Map)['pin'].toString().length, 6);
    final ai = await d.handle('POST', '/ai/assistant', null, {'message': 'bakery under 2 KWD'});
    expect(ai['reply'], isA<String>());
  });
}
