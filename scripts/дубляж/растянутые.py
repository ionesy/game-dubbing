# -*- coding: utf-8 -*-
"""Находит готовые реплики, которым дали больше времени, чем нужно медленной
речи (генератор.max_seconds) — там модель вставляет английское бормотание.
С ключом --удалить стирает их .ogg — генератор переделает.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402
import soundfile as sf      # noqa: E402

bad, checked = [], 0
for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t'):
    if not r['голос']:
        continue
    p = os.path.join(G.DONE, r['голос'], r['ключ'] + '.ogg')
    if not os.path.exists(p):
        continue
    checked += 1
    t = G.clean_ru(r['текст'])
    L = sum(c.isalpha() for c in t)
    cap = G.max_seconds(L, t.count('...') + t.count('…'))
    d = sf.info(p).duration
    if d > cap + 0.4:
        bad.append((p, d, cap, t))
print('проверено %d, растянуто %d' % (checked, len(bad)))
for p, d, c, t in bad[:8]:
    print('  %.1f с (надо до %.1f): %s' % (d, c, t[:60]))
if '--удалить' in sys.argv:
    for p, *_ in bad:
        os.remove(p)
    print('удалено', len(bad))
