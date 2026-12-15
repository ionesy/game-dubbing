# -*- coding: utf-8 -*-
"""Разложить реплики голоса 54 (DLC nhm_adult_citizen_4, голос из 36) на слух."""
import csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A
from образцы_голосов import decode
R = os.path.dirname(HERE)
T = r'D:\Claude\Корзина\проверка-правок\dlc54'
O = os.path.join(R, 'голоса-клон', 'сравнение', 'правки голосов 3')
os.makedirs(O, exist_ok=True)
V = 'nhm_adult_citizen_4'
files, _ = A.read_pamt('dlc/dlc_01/0006')
bs = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
rows = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, 'реплики-dlc.tsv'), encoding='utf-8'), delimiter='\t') if r['голос'] == V}
n = 0
for k in sorted(os.listdir(os.path.join(T, V))):
    k = k[:-4]
    n += 1
    base = os.path.join(O, '54 — фраза 3 мужской' if k == 'aidialogstringinfo_marryyou_52886' else '54 — фраза %d' % n)
    decode(bs[(V + '_' + k).lower()], base + ' — оригинал.wav')
    os.replace(os.path.join(T, V, k + '.ogg'), base + ' — дубляж.ogg')
    print(n, rows[k]['текст'])
for l in open(os.path.join(T, 'подбор.tsv'), encoding='utf-8'):
    if l.startswith(V):
        print(l.strip()[:200])
