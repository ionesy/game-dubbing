# -*- coding: utf-8 -*-
"""После пересборки установщика (10.12.2026): в игре уже стоит наш звук, поэтому отпечатки английских оригиналов
(sha1_original) берём из прежней сборки data (там они сняты с чистой игры после патча) по (paz, смещение).
Потом data → data-до-правок-10.12, data-новая → data."""
import os, sys
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'установщик')
old, new = os.path.join(D, 'data'), os.path.join(D, 'data-новая')
for tag in ('game', 'dlc'):
    ref = {}
    for l in open(os.path.join(old, 'manifest-%s.tsv' % tag), encoding='utf-8').read().splitlines()[1:]:
        x = l.split('\t')
        if len(x) > 6: ref[(x[0], x[1], x[2])] = x[5]
    lines = open(os.path.join(new, 'manifest-%s.tsv' % tag), encoding='utf-8').read().splitlines()
    out, miss, ch = [lines[0]], 0, 0
    for l in lines[1:]:
        if not l: continue
        x = l.split('\t'); h = ref.get((x[0], x[1], x[2]))
        if h is None: miss += 1
        elif h != x[5]: x[5] = h; ch += 1
        out.append('\t'.join(x))
    open(os.path.join(new, 'manifest-%s.tsv' % tag), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print(tag, 'строк', len(out) - 1, 'отпечаток из прежней сборки', ch, 'нет в прежней', miss)
    if miss: sys.exit('есть слоты, которых не было в прежней сборке — не меняю папки')
for a, b in ((old, os.path.join(os.path.dirname(D), 'установщик-data-до-правок-15.12')), (new, old)):
    os.rename(a, b)
print('data заменена')
