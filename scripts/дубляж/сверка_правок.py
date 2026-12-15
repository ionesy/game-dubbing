# -*- coding: utf-8 -*-
"""Сверка: генератор с голоса-правки.tsv даёт то, что Anatoly выбрал на пробе (27.11.2026).
B у 04, 11, 20, 50 — сравнение с файлами «правки голосов»; 54 — кладёт результат на слух
в «правки голосов 2»."""
import glob
import os
import shutil
import numpy as np
import soundfile as sf

R = r'D:\Дубляж\Crimson Desert'
T = r'D:\Claude\Корзина\проверка-правок'
P1 = os.path.join(R, 'голоса-клон', 'сравнение', 'правки голосов')
P2 = os.path.join(R, 'голоса-клон', 'сравнение', 'правки голосов 2')
CHECK = [('игра', 'unique_shop_shay_research', 'aidialogstringinfo_affinity_high_53792', '04'),
         ('игра', 'unique_witch', 'aidialogstringinfo_affinity_high_53266', '11'),
         ('игра', 'unique_bilwise', 'meetalustain_1100_npc_00_00007', '20'),
         ('dlc', 'nhm_child_citizen_1', 'greymanecamp_3300_dlc_npc_02_00072', '50')]
for p, v, k, n in CHECK:
    x, _ = sf.read(glob.glob(os.path.join(P1, n + ' * — B *'))[0])
    y, _ = sf.read(os.path.join(T, p, v, k + '.ogg'))
    m = min(len(x), len(y))
    print('%s %s: генератор и выбранный B совпадают на %.2f' % (n, v, np.corrcoef(x[:m], y[:m])[0, 1]))
src = os.path.join(T, 'dlc', 'nhm_adult_citizen_4', 'common_wedding_01_npc_03_00008.ogg')
name = '54 nhm_adult_citizen_4 (DLC)'
shutil.copyfile(os.path.join(P1, name + ' — 0 оригинал.wav'), os.path.join(P2, name + ' — 0 оригинал.wav'))
shutil.copyfile(os.path.join(P1, name + ' — 1 было.ogg'), os.path.join(P2, name + ' — 1 было.ogg'))
shutil.copyfile(src, os.path.join(P2, name + ' — 2 голос из 36.ogg'))
print('54 — положен в «правки голосов 2»')
