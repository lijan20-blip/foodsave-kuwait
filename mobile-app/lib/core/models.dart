/// Lightweight models mapped from API JSON. Money is integer fils (1 KWD = 1000 fils).
class Money {
  const Money(this.fils);
  final int fils;
  factory Money.fromJson(dynamic j) => Money((j as Map)['fils'] as int);
  String get kwd => (fils / 1000).toStringAsFixed(3);
}

class Bilingual {
  const Bilingual(this.en, this.ar);
  final String en;
  final String ar;
  String of(String lang) => lang == 'ar' && ar.isNotEmpty ? ar : en;
}

class Merchant {
  Merchant({required this.id, required this.name, required this.rating, required this.ratingCount, this.logoUrl});
  final int id;
  final Bilingual name;
  final double rating;
  final int ratingCount;
  final String? logoUrl;

  factory Merchant.fromJson(Map<String, dynamic> j) => Merchant(
        id: j['id'] as int,
        name: Bilingual(j['name_en'] as String, (j['name_ar'] ?? '') as String),
        rating: (j['rating'] as num?)?.toDouble() ?? 0,
        ratingCount: (j['rating_count'] as int?) ?? 0,
        logoUrl: j['logo_url'] as String?,
      );
}

class Branch {
  Branch({required this.id, required this.name, required this.lat, required this.lng, required this.area,
      required this.governorate, this.instructions});
  final int id;
  final Bilingual name;
  final double lat;
  final double lng;
  final Bilingual area;
  final Bilingual governorate;
  final String? instructions;

  factory Branch.fromJson(Map<String, dynamic> j) {
    final area = j['area'] as Map<String, dynamic>?;
    final gov = j['governorate'] as Map<String, dynamic>;
    return Branch(
      id: j['id'] as int,
      name: Bilingual(j['name_en'] as String, (j['name_ar'] ?? '') as String),
      lat: (j['lat'] as num).toDouble(),
      lng: (j['lng'] as num).toDouble(),
      area: Bilingual((area?['name_en'] ?? '') as String, (area?['name_ar'] ?? '') as String),
      governorate: Bilingual(gov['name_en'] as String, gov['name_ar'] as String),
      instructions: j['collection_instructions'] as String?,
    );
  }
}

class Listing {
  Listing({
    required this.id,
    required this.title,
    required this.description,
    required this.imageUrl,
    required this.merchant,
    required this.branch,
    required this.price,
    required this.originalPrice,
    required this.discountPercent,
    required this.quantityAvailable,
    required this.pickupStart,
    required this.pickupEnd,
    required this.allergens,
    required this.dietary,
    required this.storage,
    required this.storageInstructions,
    required this.purchasable,
    required this.isFlash,
    required this.isDemo,
    this.distanceKm,
    this.categoryIcon = '🍽',
  });

  final int id;
  final Bilingual title;
  final Bilingual description;
  final String? imageUrl;
  final Merchant merchant;
  final Branch branch;
  final Money price;
  final Money originalPrice;
  final int discountPercent;
  final int quantityAvailable;
  final DateTime pickupStart;
  final DateTime pickupEnd;
  final List<String> allergens;
  final List<String> dietary;
  final String storage;
  final String storageInstructions;
  final bool purchasable;
  final bool isFlash;
  final bool isDemo;
  final double? distanceKm;
  final String categoryIcon;

  Money get savings => Money(originalPrice.fils - price.fils);
  Duration get timeLeft => pickupEnd.difference(DateTime.now());

  factory Listing.fromJson(Map<String, dynamic> j) => Listing(
        id: j['id'] as int,
        title: Bilingual(j['title_en'] as String, j['title_ar'] as String),
        description: Bilingual((j['description_en'] ?? '') as String, (j['description_ar'] ?? '') as String),
        imageUrl: j['image_url'] as String?,
        merchant: Merchant.fromJson(j['merchant'] as Map<String, dynamic>),
        branch: Branch.fromJson(j['branch'] as Map<String, dynamic>),
        price: Money.fromJson(j['price']),
        originalPrice: Money.fromJson(j['original_price']),
        discountPercent: j['discount_percent'] as int,
        quantityAvailable: j['quantity_available'] as int,
        pickupStart: DateTime.parse(j['pickup_start'] as String).toLocal(),
        pickupEnd: DateTime.parse(j['pickup_end'] as String).toLocal(),
        allergens: List<String>.from(j['allergens'] as List),
        dietary: List<String>.from(j['dietary'] as List),
        storage: j['storage'] as String,
        storageInstructions: (j['storage_instructions'] ?? '') as String,
        purchasable: j['purchasable'] as bool,
        isFlash: (j['is_flash'] ?? false) as bool,
        isDemo: (j['is_demo'] ?? false) as bool,
        distanceKm: (j['distance_km'] as num?)?.toDouble(),
        categoryIcon: ((j['category'] as Map?)?['icon'] ?? '🍽') as String,
      );
}

class OrderItem {
  OrderItem(this.title, this.quantity, this.unitPrice);
  final Bilingual title;
  final int quantity;
  final Money unitPrice;
}

class Order {
  Order({
    required this.id,
    required this.code,
    required this.status,
    required this.merchant,
    required this.branch,
    required this.items,
    required this.total,
    required this.savings,
    required this.pickupDeadline,
    this.pin,
    this.qrPayload,
  });

  final int id;
  final String code;
  final String status;
  final Merchant merchant;
  final Branch branch;
  final List<OrderItem> items;
  final Money total;
  final Money savings;
  final DateTime pickupDeadline;
  final String? pin;
  final String? qrPayload;

  bool get collectable => const ['paid', 'confirmed', 'ready'].contains(status);

  factory Order.fromJson(Map<String, dynamic> j) {
    final pickup = j['pickup'] as Map<String, dynamic>?;
    return Order(
      id: j['id'] as int,
      code: j['code'] as String,
      status: j['status'] as String,
      merchant: Merchant.fromJson(j['merchant'] as Map<String, dynamic>),
      branch: Branch.fromJson(j['branch'] as Map<String, dynamic>),
      items: (j['items'] as List)
          .map((i) => OrderItem(Bilingual(i['title_en'] as String, i['title_ar'] as String), i['quantity'] as int,
              Money.fromJson(i['unit_price'])))
          .toList(),
      total: Money.fromJson(j['total']),
      savings: Money.fromJson(j['savings']),
      pickupDeadline: DateTime.parse(j['pickup_deadline'] as String).toLocal(),
      pin: pickup?['pin'] as String?,
      qrPayload: pickup?['qr_payload'] as String?,
    );
  }
}
