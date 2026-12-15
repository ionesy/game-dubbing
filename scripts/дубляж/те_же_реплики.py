# -*- coding: utf-8 -*-
"""Достаёт из игры (пакет 0006) звук тех же реплик, что в ru.txt, — game-NN.wav.

И проверяет, заменён ли файл модом: сравнивает байты с N.paz.orig
по тому же смещению (мод правит .paz на месте, оригинал кладёт рядом).
Только чтение файлов игры.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A                       # noqa: E402
from образцы_голосов import decode, OUT  # noqa: E402


def differs_from_orig(e):
    orig = e['paz'] + '.orig'
    if not os.path.exists(orig):
        return None
    with open(e['paz'], 'rb') as f:
        f.seek(e['offset']); a = f.read(e['comp'])
    with open(orig, 'rb') as f:
        f.seek(e['offset']); b = f.read(e['comp'])
    return a != b


files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
voices = sys.argv[1:] or sorted(d for d in os.listdir(OUT) if os.path.isfile(os.path.join(OUT, d, 'ru.txt')))
for v in voices:
    d = os.path.join(OUT, v)
    keys = [l.split('\t')[0] for l in open(os.path.join(d, 'ru.txt'), encoding='utf-8') if '\t' in l]
    for i, k in enumerate(keys):
        e = by_stem.get((v + '_' + k).lower())
        if not e:
            print('%-22s %d нет звука' % (v, i)); continue
        try:
            decode(e, os.path.join(d, 'game-%02d.wav' % i))
        except subprocess.CalledProcessError:
            print('%-22s %d не декодируется' % (v, i)); continue
        print('%-22s %d %s  отличается от .orig: %s' % (v, i, os.path.basename(e['paz']), differs_from_orig(e)))
