import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/api_client.dart';
import '../core/i18n.dart';
import '../core/theme.dart';
import '../state/providers.dart';

class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  final _pc = PageController();
  int _page = 0;

  static const _slides = [
    ('assets/food/bakery.jpg', 'Rescue delicious surplus food', 'أنقذ طعاماً فائضاً لذيذاً',
        'Restaurants, bakeries and supermarkets across Kuwait list safe, unsold food at up to 70% off.',
        'مطاعم ومخابز وأسواق في أنحاء الكويت تعرض طعاماً آمناً غير مباع بخصم يصل إلى ٧٠٪.'),
    ('assets/food/machboos.jpg', 'Reserve, pay, pick up', 'احجز، ادفع، استلم',
        'Pay with KNET or card, show your QR code and collect within the pickup window.',
        'ادفع عبر كي نت أو البطاقة، واعرض رمز QR واستلم خلال وقت الاستلام.'),
    ('assets/food/produce.jpg', 'Make a real impact', 'اصنع أثراً حقيقياً',
        'Every rescue saves money and cuts food waste and CO₂ — tracked in your impact dashboard.',
        'كل عملية إنقاذ توفر المال وتقلل هدر الطعام والانبعاثات — في لوحة أثرك.'),
  ];

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(settingsProvider);
    final ar = s.lang == 'ar';
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
            gradient: RadialGradient(center: Alignment.topCenter, radius: 1.4, colors: [Color(0xFF10B981), Brand.forest])),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(22),
            child: Column(children: [
              Row(children: [
                const Icon(Icons.eco_rounded, color: Brand.mint),
                const SizedBox(width: 8),
                Text(ar ? 'فود سيف الكويت' : 'FoodSave Kuwait',
                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 18)),
                const Spacer(),
                TextButton(
                    onPressed: () => ref.read(settingsProvider.notifier).setLang(ar ? 'en' : 'ar'),
                    child: Text(ar ? 'English' : 'العربية', style: const TextStyle(color: Colors.white))),
              ]),
              Expanded(
                child: PageView.builder(
                  controller: _pc,
                  itemCount: _slides.length,
                  onPageChanged: (i) => setState(() => _page = i),
                  itemBuilder: (_, i) {
                    final sl = _slides[i];
                    return Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                      ClipOval(child: Image.asset(sl.$1, width: 260, height: 260, fit: BoxFit.cover)),
                      const SizedBox(height: 32),
                      Text(ar ? sl.$3 : sl.$2, textAlign: TextAlign.center,
                          style: const TextStyle(color: Colors.white, fontSize: 28, fontWeight: FontWeight.w800)),
                      const SizedBox(height: 12),
                      Text(ar ? sl.$5 : sl.$4, textAlign: TextAlign.center,
                          style: const TextStyle(color: Colors.white70, fontSize: 15, height: 1.5)),
                    ]);
                  },
                ),
              ),
              Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                for (var i = 0; i < _slides.length; i++)
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    margin: const EdgeInsets.all(3),
                    width: i == _page ? 24 : 8,
                    height: 8,
                    decoration: BoxDecoration(
                        color: i == _page ? Brand.lime : Colors.white38, borderRadius: BorderRadius.circular(4)),
                  ),
              ]),
              const SizedBox(height: 18),
              FilledButton(
                style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: Brand.forest),
                onPressed: () {
                  if (_page < _slides.length - 1) {
                    _pc.nextPage(duration: const Duration(milliseconds: 300), curve: Curves.easeOut);
                  } else {
                    ref.read(settingsProvider.notifier).setOnboarded();
                  }
                },
                child: Text(_page < _slides.length - 1 ? (ar ? 'التالي' : 'Next') : (ar ? 'ابدأ الآن' : 'Get started')),
              ),
              TextButton(
                  onPressed: () => ref.read(settingsProvider.notifier).setOnboarded(),
                  child: Text(ar ? 'تخطي' : 'Skip', style: const TextStyle(color: Colors.white))),
            ]),
          ),
        ),
      ),
    );
  }
}

/// Phone (+965) + SMS OTP sign-in. Returns true when signed in.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _phone = TextEditingController();
  final _name = TextEditingController();
  final _code = TextEditingController();
  String? _normalized;
  String? _devCode;
  String? _error;
  bool _busy = false;

  Future<void> _send() async {
    setState(() { _busy = true; _error = null; });
    try {
      final r = await ref.read(apiProvider).post('/auth/otp/request', {'phone': _phone.text});
      setState(() {
        _normalized = r['phone'] as String;
        _devCode = r['dev_code'] as String?; // only present in local development
      });
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      setState(() => _busy = false);
    }
  }

  Future<void> _verify() async {
    setState(() { _busy = true; _error = null; });
    final api = ref.read(apiProvider);
    try {
      final r = await api.post('/auth/otp/verify',
          {'phone': _normalized, 'code': _code.text, 'name': _name.text.isEmpty ? null : _name.text, 'privacy_consent': true});
      await api.saveToken(r['token'] as String);
      ref.read(settingsProvider.notifier).setSignedIn(true);
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(settingsProvider).lang;
    final otpStage = _normalized != null;
    return Scaffold(
      appBar: AppBar(),
      body: ListView(padding: const EdgeInsets.all(22), children: [
        const Icon(Icons.eco_rounded, size: 48, color: Brand.emerald),
        const SizedBox(height: 16),
        Text(tr(lang, 'signIn'), style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 6),
        Text(otpStage ? '${tr(lang, 'enterCode')} · $_normalized' : tr(lang, 'tagline'),
            style: const TextStyle(color: Brand.muted)),
        const SizedBox(height: 24),
        if (!otpStage) ...[
          Directionality(
            textDirection: TextDirection.ltr,
            child: TextField(
              controller: _phone,
              keyboardType: TextInputType.phone,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(8)],
              decoration: InputDecoration(prefixText: '🇰🇼 +965  ', labelText: tr(lang, 'phone'), hintText: '5XXX XXXX'),
            ),
          ),
          const SizedBox(height: 12),
          TextField(controller: _name, decoration: InputDecoration(labelText: lang == 'ar' ? 'اسمك (اختياري)' : 'Your name (optional)')),
          const SizedBox(height: 18),
          FilledButton(onPressed: _busy ? null : _send, child: Text(tr(lang, 'sendCode'))),
        ] else ...[
          Directionality(
            textDirection: TextDirection.ltr,
            child: TextField(
              controller: _code,
              autofocus: true,
              keyboardType: TextInputType.number,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 28, letterSpacing: 12, fontWeight: FontWeight.w800),
              inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(6)],
              autofillHints: const [AutofillHints.oneTimeCode],
              onChanged: (v) => v.length == 6 ? _verify() : null,
            ),
          ),
          if (_devCode != null)
            Container(
              margin: const EdgeInsets.only(top: 14),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: const Color(0xFFFEF3C7), borderRadius: BorderRadius.circular(12)),
              child: Text('🔧 ${tr(lang, 'devCode')}: $_devCode',
                  style: const TextStyle(color: Color(0xFF92400E), fontWeight: FontWeight.w600)),
            ),
          const SizedBox(height: 18),
          FilledButton(onPressed: _busy ? null : _verify, child: Text(tr(lang, 'verify'))),
        ],
        if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_error!, style: const TextStyle(color: Brand.red))),
        const SizedBox(height: 10),
        TextButton(onPressed: () => Navigator.pop(context, false), child: Text(tr(lang, 'guest'))),
      ]),
    );
  }
}

/// Ensures the user is signed in, opening the login screen when needed.
Future<bool> requireLogin(BuildContext context, WidgetRef ref) async {
  if (ref.read(apiProvider).isSignedIn) return true;
  final ok = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => const LoginScreen()));
  return ok ?? false;
}
