import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../core/api_client.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';

class CartScreen extends ConsumerStatefulWidget {
  const CartScreen({super.key});

  @override
  ConsumerState<CartScreen> createState() => _CartScreenState();
}

class _CartScreenState extends ConsumerState<CartScreen> {
  String _method = 'knet';
  final _coupon = TextEditingController();
  bool _busy = false;
  // One idempotency key per checkout attempt prevents double charging on retries.
  final String _idempotencyKey = '${DateTime.now().microsecondsSinceEpoch}-${Random.secure().nextInt(1 << 32)}';

  Future<void> _checkout() async {
    setState(() => _busy = true);
    final api = ref.read(apiProvider);
    final lang = ref.read(settingsProvider).lang;
    try {
      final r = await api.post('/checkout', {
        'payment_method': _method,
        'coupon_code': _coupon.text.isEmpty ? null : _coupon.text,
        'idempotency_key': _idempotencyKey,
      });
      final order = Order.fromJson(r['order'] as Map<String, dynamic>);
      final payment = r['payment'] as Map<String, dynamic>?;
      if (payment != null && mounted) {
        // Local demo: simulated KNET sheet. Production: open the gateway's hosted page (WebView / browser).
        final approve = await showModalBottomSheet<bool>(
          context: context,
          builder: (c) => Padding(
            padding: const EdgeInsets.all(24),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Text(tr(lang, 'demoPay'), style: const TextStyle(color: Color(0xFF92400E), fontWeight: FontWeight.w700)),
              const SizedBox(height: 12),
              Text('KNET · ${order.code}', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
              Text(kwd(lang, order.total.kwd),
                  style: const TextStyle(fontSize: 30, fontWeight: FontWeight.w800, color: Brand.emerald)),
              const SizedBox(height: 16),
              FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(tr(lang, 'approve'))),
              TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr(lang, 'decline'))),
            ]),
          ),
        );
        await api.completeMockPayment(payment['provider_ref'] as String, approve: approve ?? false);
        if (approve != true) {
          if (mounted) Navigator.pop(context);
          return;
        }
      }
      ref.invalidate(ordersProvider);
      if (mounted) {
        Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => OrderDetailScreen(id: order.id, celebrate: true)));
      }
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(settingsProvider).lang;
    final cart = ref.watch(cartProvider);
    return Scaffold(
      appBar: AppBar(title: Text(tr(lang, 'cart'))),
      body: cart.when(
        loading: () => const SkeletonList(),
        error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
        data: (c) {
          final items = (c['items'] as List).cast<Map<String, dynamic>>();
          if (items.isEmpty) return EmptyState(emoji: '🛍️', title: lang == 'ar' ? 'السلة فارغة' : 'Your cart is empty');
          return ListView(padding: const EdgeInsets.all(18), children: [
            for (final i in items)
              Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: ListTile(
                  contentPadding: const EdgeInsets.all(10),
                  leading: FoodImage(i['listing']['image_url'] as String?, width: 64, height: 64, radius: 12),
                  title: Text(Listing.fromJson(i['listing'] as Map<String, dynamic>).title.of(lang)),
                  subtitle: Text('${i['quantity']} × ${kwd(lang, Money.fromJson(i['listing']['price']).kwd)}'),
                  trailing: IconButton(
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () async {
                      await ref.read(apiProvider).patch('/cart/items/${i['id']}', null, {'quantity': 0});
                      ref.invalidate(cartProvider);
                    },
                  ),
                ),
              ),
            const SizedBox(height: 8),
            TextField(controller: _coupon, decoration: InputDecoration(labelText: tr(lang, 'coupon'), hintText: 'RESCUE10')),
            const SizedBox(height: 16),
            Text(tr(lang, 'payment'), style: const TextStyle(fontWeight: FontWeight.w700)),
            for (final m in const [('knet', 'KNET', '🏦'), ('card', 'Visa / Mastercard', '💳'), ('apple_pay', 'Apple Pay', ''), ('cash', 'Cash on pickup', '💵')])
              RadioListTile<String>(
                value: m.$1,
                groupValue: _method,
                onChanged: (v) => setState(() => _method = v!),
                title: Text('${m.$3} ${m.$2}'),
              ),
            const Divider(),
            ListTile(title: Text(tr(lang, 'subtotal')), trailing: Text(kwd(lang, Money.fromJson(c['subtotal']).kwd),
                style: const TextStyle(fontWeight: FontWeight.w800))),
            ListTile(title: Text(tr(lang, 'youSave'), style: const TextStyle(color: Brand.emerald)),
                trailing: Text(kwd(lang, Money.fromJson(c['savings']).kwd), style: const TextStyle(color: Brand.emerald))),
            const SizedBox(height: 12),
            FilledButton(onPressed: _busy ? null : _checkout, child: Text('${tr(lang, 'pay')} · ${kwd(lang, Money.fromJson(c['subtotal']).kwd)}')),
            const SizedBox(height: 8),
            const Text('🔒 Paid via a licensed gateway. Card details are never stored by FoodSave.',
                textAlign: TextAlign.center, style: TextStyle(color: Brand.muted, fontSize: 12)),
          ]);
        },
      ),
    );
  }
}

class OrderDetailScreen extends ConsumerWidget {
  const OrderDetailScreen({super.key, required this.id, this.celebrate = false});
  final int id;
  final bool celebrate;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = ref.watch(settingsProvider).lang;
    return Scaffold(
      appBar: AppBar(),
      body: ref.watch(orderProvider(id)).when(
            loading: () => const SkeletonList(),
            error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
            data: (o) => ListView(padding: const EdgeInsets.all(20), children: [
              Text(o.code, textAlign: TextAlign.center, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
              Center(child: Chip(label: Text(o.status.replaceAll('_', ' ')))),
              if (o.collectable && o.qrPayload != null) ...[
                Text('${celebrate ? '🎉 ' : ''}${tr(lang, 'orderConfirmed')}', textAlign: TextAlign.center,
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
                const SizedBox(height: 16),
                Center(
                  child: Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(24)),
                    child: QrImageView(
                      data: o.qrPayload!,
                      size: 220,
                      eyeStyle: const QrEyeStyle(eyeShape: QrEyeShape.square, color: Brand.forest),
                      dataModuleStyle: const QrDataModuleStyle(dataModuleShape: QrDataModuleShape.square, color: Brand.forest),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                Text(tr(lang, 'showQr'), textAlign: TextAlign.center, style: const TextStyle(color: Brand.muted)),
                const SizedBox(height: 10),
                Text(tr(lang, 'pin'), textAlign: TextAlign.center, style: const TextStyle(color: Brand.muted)),
                Text(o.pin ?? '', textAlign: TextAlign.center, textDirection: TextDirection.ltr,
                    style: const TextStyle(fontSize: 34, fontWeight: FontWeight.w800, letterSpacing: 10)),
              ],
              const SizedBox(height: 16),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(children: [
                    ListTile(contentPadding: EdgeInsets.zero, title: Text(o.branch.name.of(lang)),
                        subtitle: Text('${tr(lang, 'pickup')}: ${TimeOfDay.fromDateTime(o.pickupDeadline).format(context)}')),
                    for (final i in o.items)
                      Row(children: [Expanded(child: Text('${i.quantity}× ${i.title.of(lang)}')), Text(kwd(lang, Money(i.unitPrice.fils * i.quantity).kwd))]),
                    const Divider(),
                    Row(children: [const Expanded(child: Text('Total', style: TextStyle(fontWeight: FontWeight.w800))), Text(kwd(lang, o.total.kwd))]),
                    Row(children: [Expanded(child: Text(tr(lang, 'youSave'), style: const TextStyle(color: Brand.emerald))),
                      Text(kwd(lang, o.savings.kwd), style: const TextStyle(color: Brand.emerald))]),
                  ]),
                ),
              ),
              if (o.collectable)
                Padding(
                  padding: const EdgeInsets.only(top: 14),
                  child: OutlinedButton(
                    onPressed: () async {
                      await ref.read(apiProvider).post('/orders/${o.id}/cancel', {'reason': 'customer_request'});
                      ref.invalidate(orderProvider(id));
                      ref.invalidate(ordersProvider);
                    },
                    child: Text(tr(lang, 'cancelOrder')),
                  ),
                ),
            ]),
          ),
    );
  }
}
