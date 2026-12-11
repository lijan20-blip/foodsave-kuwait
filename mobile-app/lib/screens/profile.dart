import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:local_auth/local_auth.dart';

import '../core/i18n.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import '../widgets/food_card.dart';
import 'listing_detail.dart';
import 'orders.dart';

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    final lang = s.lang;
    if (!s.signedIn) return SignInPrompt(lang: lang);
    final me = ref.watch(meProvider);
    final impact = ref.watch(impactProvider);
    return Scaffold(
      appBar: AppBar(title: Text(tr(lang, 'profile'))),
      body: me.when(
        loading: () => const SkeletonList(),
        error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
        data: (u) {
          final rw = u['rewards'] as Map<String, dynamic>;
          final level = rw['level'] as Map;
          final next = rw['next_level'] as Map?;
          final pts = rw['points'] as int;
          final progress = next == null ? 1.0 : ((pts - (level['min'] as int)) / ((next['min'] as int) - (level['min'] as int))).clamp(0.0, 1.0);
          return ListView(padding: const EdgeInsets.fromLTRB(18, 4, 18, 100), children: [
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: CircleAvatar(radius: 28, backgroundColor: Brand.emerald,
                  child: Text(((u['name'] as String?)?.isNotEmpty ?? false) ? (u['name'] as String)[0] : 'F',
                      style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800))),
              title: Text((u['name'] as String?)?.isNotEmpty == true ? u['name'] as String : 'FoodSaver',
                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
              subtitle: Text((u['phone'] ?? u['email'] ?? '') as String),
            ),
            Container(
              margin: const EdgeInsets.symmetric(vertical: 12),
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(24),
                  gradient: const RadialGradient(center: Alignment.topRight, radius: 1.6, colors: [Color(0xFF10B981), Brand.forest])),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(tr(lang, 'rewards'), style: const TextStyle(color: Colors.white70)),
                Row(children: [
                  Expanded(child: Text('🏅 ${lang == 'ar' ? level['ar'] : level['en']}',
                      style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800))),
                  Text('$pts ${tr(lang, 'points')}', style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800)),
                ]),
                const SizedBox(height: 10),
                ClipRRect(borderRadius: BorderRadius.circular(6),
                    child: LinearProgressIndicator(value: progress, minHeight: 9, color: Brand.lime, backgroundColor: Colors.white24)),
              ]),
            ),
            Text(tr(lang, 'impact'), style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
            const SizedBox(height: 10),
            impact.when(
              loading: () => const SizedBox(height: 120),
              error: (e, _) => Text(e.toString()),
              data: (i) => GridView.count(
                crossAxisCount: 2,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                mainAxisSpacing: 12,
                crossAxisSpacing: 12,
                childAspectRatio: 1.6,
                children: [
                  _stat('🍱', '${i['meals_rescued']}', tr(lang, 'meals')),
                  _stat('⚖️', '${i['food_saved_kg']}', tr(lang, 'kg')),
                  _stat('🌍', '${i['co2e_avoided_kg']}', tr(lang, 'co2')),
                  _stat('💰', kwd(lang, (i['money_saved'] as Map)['kwd'] as String), tr(lang, 'saved')),
                ],
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: Column(children: [
                ListTile(leading: const Icon(Icons.language), title: Text(tr(lang, 'language')),
                    trailing: Text(lang == 'ar' ? 'العربية' : 'English'),
                    onTap: () => ref.read(settingsProvider.notifier).setLang(lang == 'ar' ? 'en' : 'ar')),
                SwitchListTile(secondary: const Icon(Icons.dark_mode_outlined), title: Text(tr(lang, 'darkMode')),
                    value: s.themeMode == ThemeMode.dark, onChanged: (_) => ref.read(settingsProvider.notifier).toggleTheme()),
                ListTile(leading: const Icon(Icons.notifications_none), title: Text(tr(lang, 'notifications')),
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen()))),
                ListTile(
                  leading: const Icon(Icons.fingerprint),
                  title: Text(tr(lang, 'biometric')),
                  onTap: () async {
                    final auth = LocalAuthentication();
                    final ok = await auth.canCheckBiometrics &&
                        await auth.authenticate(localizedReason: 'Unlock FoodSave Kuwait');
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(ok ? '✅' : '—')));
                    }
                  },
                ),
              ]),
            ),
            const SizedBox(height: 12),
            Card(
              child: Column(children: [
                ListTile(
                  leading: const Icon(Icons.logout),
                  title: Text(tr(lang, 'logout')),
                  onTap: () async {
                    final api = ref.read(apiProvider);
                    await api.post('/auth/logout').catchError((_) => <String, dynamic>{});
                    await api.saveToken(null);
                    ref.read(settingsProvider.notifier).setSignedIn(false);
                  },
                ),
                ListTile(
                  leading: const Icon(Icons.delete_outline, color: Brand.red),
                  title: Text(tr(lang, 'deleteAccount'), style: const TextStyle(color: Brand.red)),
                  onTap: () async {
                    final ok = await showDialog<bool>(
                      context: context,
                      builder: (c) => AlertDialog(
                        title: Text(tr(lang, 'deleteAccount')),
                        actions: [
                          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
                          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Delete')),
                        ],
                      ),
                    );
                    if (ok != true) return;
                    final api = ref.read(apiProvider);
                    await api.delete('/auth/me');
                    await api.saveToken(null);
                    ref.read(settingsProvider.notifier).setSignedIn(false);
                  },
                ),
              ]),
            ),
          ]);
        },
      ),
    );
  }

  Widget _stat(String emoji, String value, String label) => Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisAlignment: MainAxisAlignment.center, children: [
            Text(emoji, style: const TextStyle(fontSize: 22)),
            Text(value, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
            Text(label, style: const TextStyle(fontSize: 11.5, color: Brand.muted)),
          ]),
        ),
      );
}

class FavoritesScreen extends ConsumerWidget {
  const FavoritesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    if (!s.signedIn) return SignInPrompt(lang: s.lang);
    return Scaffold(
      appBar: AppBar(title: Text(tr(s.lang, 'favorites'))),
      body: ref.watch(favoritesProvider).when(
            loading: () => const SkeletonList(),
            error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
            data: (items) => items.isEmpty
                ? EmptyState(emoji: '💚', title: tr(s.lang, 'noFav'))
                : ListView.separated(
                    padding: const EdgeInsets.fromLTRB(18, 8, 18, 100),
                    itemCount: items.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 14),
                    itemBuilder: (_, i) => FoodCard(
                      listing: items[i],
                      lang: s.lang,
                      width: null,
                      onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ListingDetailScreen(id: items[i].id))),
                    ),
                  ),
          ),
    );
  }
}

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    if (!s.signedIn) return SignInPrompt(lang: s.lang);
    String L(Map m, String b) => (s.lang == 'ar' ? m['${b}_ar'] : m['${b}_en']) as String? ?? '';
    return Scaffold(
      appBar: AppBar(title: Text(tr(s.lang, 'notifications')), actions: [
        TextButton(
          onPressed: () async {
            await ref.read(apiProvider).post('/notifications/read-all');
            ref.invalidate(notificationsProvider);
          },
          child: Text(s.lang == 'ar' ? 'تعليم الكل كمقروء' : 'Mark all read'),
        ),
      ]),
      body: ref.watch(notificationsProvider).when(
            loading: () => const SkeletonList(),
            error: (e, _) => EmptyState(emoji: '⚠️', title: e.toString()),
            data: (n) {
              final items = (n['data'] as List).cast<Map<String, dynamic>>();
              if (items.isEmpty) return const EmptyState(emoji: '🔕', title: '—');
              return ListView.separated(
                padding: const EdgeInsets.all(18),
                itemCount: items.length,
                separatorBuilder: (_, __) => const SizedBox(height: 10),
                itemBuilder: (_, i) {
                  final x = items[i];
                  return Card(
                    child: ListTile(
                      leading: const CircleAvatar(backgroundColor: Brand.mint, child: Icon(Icons.notifications, color: Brand.forest)),
                      title: Text(L(x, 'title'), style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text(L(x, 'body')),
                      trailing: x['read'] == true ? null : const Icon(Icons.circle, size: 10, color: Brand.emerald),
                    ),
                  );
                },
              );
            },
          ),
    );
  }
}
