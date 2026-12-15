# -*- coding: utf-8 -*-
"""Скан «ё, прочитанной как е» (10.12.2026, Anatoly: «ползет» звучит через «е»).
Слово в тексте без ё, по словарю pymorphy3 ВСЕ разборы с ё (однозначно: ползет → ползёт), а RUAccent в этой
реплике оставил «е». Итог: дубляж-готово\\скан-ё.tsv (слово, исправление, реплик) и скан-ё-реплики.tsv."""
import csv, os, re, sys
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import генератор as G
import pymorphy3
from ruaccent import RUAccent
morph = pymorphy3.MorphAnalyzer()
_cache = {}
def yo(w):
    if w not in _cache:
        ps = morph.parse(w)
        ws = {p.word for p in ps}
        _cache[w] = next(iter(ws)) if ps and all('ё' in x for x in ws) and len(ws) == 1 else None
    return _cache[w]
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False); G.fix_onnx_inputs(acc)
female = G.female_voices()
bad = Counter(); ex = {}; rows_out = []
for tsv, pack in (('реплики.tsv', 'игра'), ('реплики-dlc.tsv', 'dlc')):
    for r in csv.DictReader(open(os.path.join(HERE, tsv), encoding='utf-8'), delimiter='\t'):
        if not r['голос']: continue
        t = G.ru_text(r, female)
        words = re.findall(r'[а-яё]+', t.lower())
        cand = {w: yo(w) for w in set(words) if 'е' in w and 'ё' not in w and w != 'все'}
        cand = {w: y for w, y in cand.items() if y}
        if not cand: continue
        s = acc.process_all(t).replace('+', '').lower()
        sw = set(re.findall(r'[а-яё]+', s))
        hit = [w for w in cand if w in sw]          # RUAccent оставил без ё
        if not hit: continue
        for w in hit:
            bad[w] += 1; ex.setdefault(w, t)
        rows_out.append('%s\t%s\t%s\t%s\t%s' % (pack, r['голос'], r['ключ'], ','.join(cand[w] for w in hit), t))
with open(os.path.join(G.ROOT, 'дубляж-готово', 'скан-ё.tsv'), 'w', encoding='utf-8') as f:
    f.write('слово\tправильно\tреплик\tпример\n')
    for w, n in bad.most_common():
        f.write('%s\t%s\t%d\t%s\n' % (w, yo(w), n, ex[w]))
open(os.path.join(G.ROOT, 'дубляж-готово', 'скан-ё-реплики.tsv'), 'w', encoding='utf-8').write('\n'.join(rows_out))
print('слов', len(bad), 'реплик', len(rows_out))
