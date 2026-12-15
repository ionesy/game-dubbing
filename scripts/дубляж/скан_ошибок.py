# -*- coding: utf-8 -*-
"""Поиск ошибок чтения, как в прослушке «Буква ё» (10.12.2026): (а) спорная ё — словарь допускает ё, RUAccent оставил е;
(б) опечатки-растяжки «должжен» — слово неизвестно словарю, а без двойной буквы известно; (в) слитные «нахрен»-слова.
Итог: дубляж-готово\\скан-ошибок.tsv (вид, слово, вариант, реплика, текст, ударения RUAccent)."""
import csv, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import генератор as G
import pymorphy3
from ruaccent import RUAccent
morph = pymorphy3.MorphAnalyzer()
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False); G.fix_onnx_inputs(acc)
female = G.female_voices()
SLANG = {'нахрен', 'нафиг', 'нахер', 'нахуй', 'нафига', 'накой', 'нахрена', 'нахера'}
out = []
def yo_any(w):
    ws = {p.word for p in morph.parse(w)}
    return sorted(x for x in ws if 'ё' in x)
for tsv, pack in (('реплики.tsv', 'игра'), ('реплики-dlc.tsv', 'dlc')):
    for r in csv.DictReader(open(os.path.join(HERE, tsv), encoding='utf-8'), delimiter='\t'):
        if not r['голос']: continue
        t = G.ru_text(r, female)
        words = set(re.findall(r'[а-яё]+', t.lower()))
        hits = []
        for w in words:
            if w in SLANG: hits.append(('слитно', w, ''))
            if len(w) > 3 and not morph.word_is_known(w):
                for i in range(len(w) - 1):
                    if w[i] == w[i + 1]:
                        c = w[:i] + w[i + 1:]
                        if morph.word_is_known(c) and c not in ('ов',):
                            hits.append(('растяжка', w, c)); break
        cand = [w for w in words if 'е' in w and 'ё' not in w and w not in ('все', 'еще') and yo_any(w)]
        stressed = None
        if cand or hits:
            stressed = G.fix_vse(t, acc.process_all(t), '')
            sw = set(re.findall(r'[а-яё]+', stressed.replace('+', '').lower()))
            for w in cand:
                if w in sw: hits.append(('ё?', w, '/'.join(yo_any(w))))
        for kind, w, alt in hits:
            out.append('\t'.join([kind, w, alt, pack, r['голос'], r['ключ'], t, stressed or '']))
open(os.path.join(G.ROOT, 'дубляж-готово', 'скан-ошибок.tsv'), 'w', encoding='utf-8').write(
    'вид\tслово\tвариант\tпакет\tголос\tключ\tтекст\tударения\n' + '\n'.join(out) + '\n')
from collections import Counter
print(Counter(x.split('\t')[0] for x in out))
