import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/api_client.dart';
import '../core/i18n.dart';
import '../core/theme.dart';
import '../state/providers.dart';
import 'listing_detail.dart';

/// FoodSave AI — answers come only from live inventory returned by the backend.
class AssistantScreen extends ConsumerStatefulWidget {
  const AssistantScreen({super.key});

  @override
  ConsumerState<AssistantScreen> createState() => _AssistantScreenState();
}

class _Msg {
  _Msg(this.text, {this.ai = false, this.results = const []});
  final String text;
  final bool ai;
  final List<Map<String, dynamic>> results;
}

class _AssistantScreenState extends ConsumerState<AssistantScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final List<_Msg> _msgs = [];
  bool _thinking = false;

  Future<void> _ask(String q) async {
    q = q.trim();
    if (q.isEmpty || _thinking) return;
    final s = ref.read(settingsProvider);
    setState(() {
      _msgs.add(_Msg(q));
      _thinking = true;
      _input.clear();
    });
    try {
      final r = await ref.read(apiProvider).post('/ai/assistant', {'message': q, 'lat': s.lat, 'lng': s.lng});
      setState(() => _msgs.add(_Msg(r['reply'] as String, ai: true,
          results: (r['results'] as List).cast<Map<String, dynamic>>())));
    } on ApiException catch (e) {
      setState(() => _msgs.add(_Msg(e.message, ai: true)));
    } finally {
      setState(() => _thinking = false);
      await Future<void>.delayed(const Duration(milliseconds: 100));
      if (_scroll.hasClients) _scroll.jumpTo(_scroll.position.maxScrollExtent);
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(settingsProvider).lang;
    final suggestions = lang == 'ar'
        ? ['كم وجبة متوفرة بالقرب مني؟', 'مخبوزات بأقل من ٢ د.ك', 'وجبات عائلية الليلة']
        : ['Find meals near Hawalli under KWD 2', 'Show me discounted bakery products', 'Vegetarian food within 3 km'];
    return Scaffold(
      appBar: AppBar(title: Row(children: [
        const Icon(Icons.auto_awesome, color: Brand.emerald),
        const SizedBox(width: 8),
        Text(tr(lang, 'assistant'), style: const TextStyle(fontSize: 18)),
      ])),
      body: Column(children: [
        Expanded(
          child: ListView(controller: _scroll, padding: const EdgeInsets.all(16), children: [
            _bubble(lang == 'ar'
                ? 'مرحباً! أنا مساعد فود سيف 🌱 اسألني عن الطعام المتاح بالقرب منك.'
                : "Hi! I'm FoodSave AI 🌱 Ask me about surplus food near you — I only answer from live inventory.", true),
            for (final m in _msgs) ...[
              _bubble(m.text, m.ai),
              if (m.results.isNotEmpty)
                SizedBox(
                  height: 92,
                  child: ListView(scrollDirection: Axis.horizontal, children: [
                    for (final r in m.results)
                      SizedBox(
                        width: 220,
                        child: Card(
                          child: ListTile(
                            title: Text((lang == 'ar' ? r['title_ar'] : r['title_en']) as String, maxLines: 1, overflow: TextOverflow.ellipsis),
                            subtitle: Text('${kwd(lang, (r['price'] as Map)['kwd'] as String)} · -${r['discount_percent']}%'),
                            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ListingDetailScreen(id: r['id'] as int))),
                          ),
                        ),
                      ),
                  ]),
                ),
            ],
            if (_thinking) _bubble('…', true),
          ]),
        ),
        SizedBox(
          height: 44,
          child: ListView(scrollDirection: Axis.horizontal, padding: const EdgeInsets.symmetric(horizontal: 12), children: [
            for (final s in suggestions)
              Padding(padding: const EdgeInsetsDirectional.only(end: 8), child: ActionChip(label: Text(s), onPressed: () => _ask(s))),
          ]),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
            child: Row(children: [
              Expanded(child: TextField(controller: _input, maxLength: 500, decoration: InputDecoration(hintText: tr(lang, 'ask'), counterText: ''),
                  onSubmitted: _ask)),
              const SizedBox(width: 8),
              IconButton.filled(onPressed: () => _ask(_input.text), icon: const Icon(Icons.send)),
            ]),
          ),
        ),
      ]),
    );
  }

  Widget _bubble(String text, bool ai) => Align(
        alignment: ai ? AlignmentDirectional.centerStart : AlignmentDirectional.centerEnd,
        child: Container(
          margin: const EdgeInsets.symmetric(vertical: 5),
          padding: const EdgeInsets.all(12),
          constraints: const BoxConstraints(maxWidth: 320),
          decoration: BoxDecoration(
            color: ai ? Theme.of(context).colorScheme.surface : Brand.emerald,
            borderRadius: BorderRadius.circular(18),
          ),
          child: Text(text, style: TextStyle(color: ai ? null : Colors.white, height: 1.4)),
        ),
      );
}
