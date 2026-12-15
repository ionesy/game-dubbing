# -*- coding: utf-8 -*-
"""Прослушка готового женского голоса Клиффа и Оонгки (полный прогон 10.12.2026, донор Дамиан).
Случайные реплики из дубляж-женский: 1 английский оригинал, 2 сейчас (мужской), 3 женский."""
import os, random, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G
from образцы_голосов import decode
from проба_правок import Pack
from род import fem

OUT = os.path.join(G.ROOT, 'Примеры', 'Прослушка 10.12', 'Женский Клифф и Оонгка — готовое')
FEM = os.path.join(G.ROOT, 'дубляж-женский')
N = {'unique_kliff': ('Клифф', 12), 'unique_oongka': ('Оонгка', 10)}
os.makedirs(OUT, exist_ok=True)
rnd = random.Random(1012)
report = ['Клифф и Оонгка женским голосом (Дамиан) — из полного прогона 10.12.2026.',
          'У каждой реплики: 1 английский оригинал, 2 сейчас (мужской), 3 женский.', '']
for dlc in (False, True):
    pk = Pack(dlc)
    for v, (who, n) in N.items():
        rows = [r for r in pk.rows if r['голос'] == v and os.path.exists(os.path.join(FEM, v, r['ключ'] + '.ogg'))
                and len(G.clean_ru(G.src_text(r))) > 35]
        take = rnd.sample(rows, min(n // 2, len(rows)))
        for r in take:
            key = r['ключ']
            k = sum(1 for f in os.listdir(OUT) if f.startswith(who) and '— 3' in f) + 1
            base = os.path.join(OUT, '%s %02d%s' % (who, k, ' (DLC)' if dlc else ''))
            decode(pk.by_stem[(v + '_' + key).lower()], base + ' — 1 английский оригинал.wav')
            old = os.path.join(G.ROOT, 'дубляж-готово', v, key + '.ogg')
            if os.path.exists(old):
                shutil.copyfile(old, base + ' — 2 сейчас (мужской).ogg')
            shutil.copyfile(os.path.join(FEM, v, key + '.ogg'), base + ' — 3 женский.ogg')
            male = G.clean_ru(G.src_text(r))
            report += [os.path.basename(base), '  EN: %s' % (pk.en[key][1] if key in pk.en else ''),
                       '  RU: %s' % fem(male), '']
open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8').write('\n'.join(report))
print('готово', len(os.listdir(OUT)))
