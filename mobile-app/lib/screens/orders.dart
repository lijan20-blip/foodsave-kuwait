import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/i18n.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';
import 'auth.dart';
import 'checkout.dart';

class OrdersScreen extends ConsumerWidget {
  const OrdersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    final lang = s.lang;
    if (!s.signedIn) return SignInPrompt(lang: lang);
    return Scaffold(
      appBar: AppBar(title: Text(tr(lang, 'orders'))),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(ordersProvider.future),
        child: ref.watch(ordersProvider).when(
              loading: () => const SkeletonList(),
              error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
              data: (orders) => orders.isEmpty
                  ? ListView(children: [EmptyState(emoji: '🥡', title: tr(lang, 'noOrders'))])
                  : ListView.separated(
                      padding: const EdgeInsets.fromLTRB(18, 8, 18, 100),
                      itemCount: orders.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 12),
                      itemBuilder: (_, i) {
                        final o = orders[i];
                        return Card(
                          child: ListTile(
                            contentPadding: const EdgeInsets.all(14),
                            title: Text(o.merchant.name.of(lang), style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('${o.code}\n${o.items.map((x) => '${x.quantity}× ${x.title.of(lang)}').join(', ')}'),
                            isThreeLine: true,
                            trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                              Text(kwd(lang, o.total.kwd), style: const TextStyle(fontWeight: FontWeight.w800)),
                              const SizedBox(height: 4),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                decoration: BoxDecoration(
                                    color: o.collectable ? const Color(0xFFDBEAFE) : Brand.mint, borderRadius: BorderRadius.circular(99)),
                                child: Text(o.status.replaceAll('_', ' '), style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700)),
                              ),
                            ]),
                            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => OrderDetailScreen(id: o.id))),
                          ),
                        );
                      },
                    ),
            ),
      ),
    );
  }
}

class SignInPrompt extends ConsumerWidget {
  const SignInPrompt({super.key, required this.lang});
  final String lang;

  @override
  Widget build(BuildContext context, WidgetRef ref) => Scaffold(
        body: EmptyState(
          emoji: '🔐',
          title: tr(lang, 'signInToReserve'),
          action: FilledButton(onPressed: () => requireLogin(context, ref), child: Text(tr(lang, 'signIn'))),
        ),
      );
}
