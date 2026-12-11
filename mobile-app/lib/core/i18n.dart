/// Minimal bilingual strings (English / Arabic). Arabic switches the app to RTL.
const Map<String, Map<String, String>> _t = {
  'en': {
    'tagline': 'Save Food. Save Money. Save the Planet.',
    'home': 'Home', 'explore': 'Explore', 'orders': 'Orders', 'favorites': 'Favorites', 'profile': 'Profile',
    'search': 'Search food, bakeries, restaurants…', 'left': 'left', 'reserve': 'Reserve', 'off': 'off',
    'signIn': 'Sign in', 'phone': 'Kuwait mobile number', 'sendCode': 'Send code', 'verify': 'Verify & continue',
    'enterCode': 'Enter the 6-digit code', 'devCode': 'Development code', 'guest': 'Browse as guest',
    'pickup': 'Pickup window', 'allergens': 'Allergens', 'dietary': 'Dietary', 'storage': 'Storage',
    'noAllergens': 'No major allergens declared', 'reserveNow': 'Reserve now', 'cart': 'Your cart',
    'pay': 'Pay', 'payment': 'Payment method', 'coupon': 'Promo code', 'subtotal': 'Subtotal', 'youSave': 'You save',
    'orderConfirmed': 'Order confirmed!', 'showQr': 'Show this QR code at pickup', 'pin': 'Pickup PIN',
    'directions': 'Directions', 'noOrders': 'No orders yet', 'noFav': 'No favorites yet', 'language': 'Language',
    'darkMode': 'Dark mode', 'logout': 'Sign out', 'deleteAccount': 'Delete account', 'impact': 'Your impact',
    'meals': 'Meals rescued', 'kg': 'kg food saved', 'co2': 'kg CO₂e avoided (est.)', 'saved': 'Money saved',
    'assistant': 'FoodSave AI', 'ask': 'Ask about food near you…', 'safetyNote':
        'The merchant confirmed this food is safe, properly stored and not plate leftovers. Check allergens and ask the merchant if unsure.',
    'demoPay': 'Demo payment — no real money', 'approve': 'Approve payment', 'decline': 'Decline',
    'signInToReserve': 'Sign in to reserve food', 'soldOut': 'Sold out', 'notifications': 'Notifications',
    'points': 'points', 'rewards': 'FoodSave Rewards', 'biometric': 'Unlock with biometrics', 'retry': 'Retry',
    'cancelOrder': 'Cancel order', 'endsIn': 'Ends in',
  },
  'ar': {
    'tagline': 'وفر الطعام، وفر المال، واحمِ البيئة.',
    'home': 'الرئيسية', 'explore': 'الخريطة', 'orders': 'الطلبات', 'favorites': 'المفضلة', 'profile': 'حسابي',
    'search': 'ابحث عن طعام، مخابز، مطاعم…', 'left': 'متبقي', 'reserve': 'احجز', 'off': 'خصم',
    'signIn': 'تسجيل الدخول', 'phone': 'رقم الهاتف الكويتي', 'sendCode': 'أرسل الرمز', 'verify': 'تحقق وتابع',
    'enterCode': 'أدخل الرمز المكون من ٦ أرقام', 'devCode': 'رمز التطوير', 'guest': 'تصفح كزائر',
    'pickup': 'وقت الاستلام', 'allergens': 'مسببات الحساسية', 'dietary': 'النظام الغذائي', 'storage': 'التخزين',
    'noAllergens': 'لا توجد مسببات حساسية رئيسية معلنة', 'reserveNow': 'احجز الآن', 'cart': 'سلتك',
    'pay': 'ادفع', 'payment': 'طريقة الدفع', 'coupon': 'رمز ترويجي', 'subtotal': 'المجموع الفرعي', 'youSave': 'وفّرت',
    'orderConfirmed': 'تم تأكيد الطلب!', 'showQr': 'اعرض رمز QR عند الاستلام', 'pin': 'رمز الاستلام',
    'directions': 'الاتجاهات', 'noOrders': 'لا توجد طلبات بعد', 'noFav': 'لا توجد مفضلة بعد', 'language': 'اللغة',
    'darkMode': 'الوضع الداكن', 'logout': 'تسجيل الخروج', 'deleteAccount': 'حذف الحساب', 'impact': 'أثرك',
    'meals': 'وجبة تم إنقاذها', 'kg': 'كغ طعام محفوظ', 'co2': 'كغ CO₂e (تقديري)', 'saved': 'المال الموفّر',
    'assistant': 'مساعد فود سيف الذكي', 'ask': 'اسأل عن الطعام القريب منك…', 'safetyNote':
        'أكد التاجر أن هذا الطعام آمن ومحفوظ بشكل صحيح وليس من بقايا الصحون. تحقق من مسببات الحساسية واسأل التاجر عند الشك.',
    'demoPay': 'دفع تجريبي — بدون أموال حقيقية', 'approve': 'الموافقة على الدفع', 'decline': 'رفض',
    'signInToReserve': 'سجّل الدخول لحجز الطعام', 'soldOut': 'نفدت الكمية', 'notifications': 'الإشعارات',
    'points': 'نقطة', 'rewards': 'مكافآت فود سيف', 'biometric': 'فتح بالبصمة', 'retry': 'إعادة المحاولة',
    'cancelOrder': 'إلغاء الطلب', 'endsIn': 'ينتهي خلال',
  },
};

String tr(String lang, String key) => _t[lang]?[key] ?? _t['en']![key] ?? key;

String kwd(String lang, String amount) => lang == 'ar' ? '$amount د.ك' : 'KWD $amount';

String fmtLeft(String lang, Duration d) {
  if (d.isNegative) return lang == 'ar' ? 'انتهى' : 'Ended';
  final h = d.inHours, m = d.inMinutes % 60;
  if (lang == 'ar') return h > 0 ? '$hس $mد' : '$m د';
  return h > 0 ? '${h}h ${m}m' : '${m}m';
}
