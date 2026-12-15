# -*- coding: utf-8 -*-
"""Находит готовые реплики, сделанные со старым запасом длины (14 букв/с),
которым по новому правилу (generator.LETTERS_PER_SEC) положено заметно больше
времени. С ключом --удалить стирает их .ogg — генератор переделает сам
(после очередного перезапуска).
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A          # noqa: E402
import генератор as G       # noqa: E402

rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
        if r['голос']]
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
bad, checked = [], 0
for r in rows:
    p = os.path.join(G.DONE, r['голос'], r['ключ'] + '.ogg')
    if not os.path.exists(p):
        continue
    e = by_stem.get((r['голос'] + '_' + r['ключ']).lower())
    if not e:
        continue
    checked += 1
    g = G.wem_seconds(e)
    if not g:
        continue
    t = G.clean_ru(r['текст'])
    L = sum(c.isalpha() for c in t)
    p_ = t.count('...') + t.count('…')
    old = max(g * 1.1, g + 0.5 * p_, L / 14 + 0.6 * p_)
    new = G.target_seconds(g, t)
    if new > old * 1.05:
        bad.append((p, old, new, t))
print('проверено %d, переделать %d' % (checked, len(bad)))
for p, o, n, t in bad[:5]:
    print('  %.1f -> %.1f с  %s' % (o, n, t[:70]))
if '--удалить' in sys.argv:
    for p, *_ in bad:
        os.remove(p)
    print('удалено', len(bad))
