# -*- coding: utf-8 -*-
"""Прослушка пилота «перевод с английского под речь» (12.12.2026), сцена reeddevil_boss_2800.
Пилот перевода\\прослушка\\: NN 0 оригинал / NN 1 сейчас в игре / NN 2 новый перевод — отдельными файлами,
«сцена — сейчас.mp3» и «сцена — новый.mp3» (реплики подряд, как в игре), список.txt с тремя текстами,
Whisper — что расслышал в новом. В игру не пишет."""
import csv
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                       # noqa: E402
import soundfile as sf                   # noqa: E402
import генератор as G                    # noqa: E402
import архив as A                        # noqa: E402
import проверка as P                     # noqa: E402
from образцы_голосов import decode       # noqa: E402
from образец_f5 import clean_en          # noqa: E402
from сопоставить import load_lines       # noqa: E402

PIL = os.path.join(G.ROOT, 'Пилот перевода')
OUT = os.path.join(PIL, 'прослушка')
NEW = os.path.join(PIL, 'озвучка')
SR = 48000
NAMES = {'unique_kliff': 'Клифф', 'unique_nairah': 'Наира', 'unique_andrew': 'Эндрю', 'unique_dwayne': 'Дуэйн',
         'unique_yann': 'Янн', 'unique_marius': 'Мариус'}


def mono(p):
    from math import gcd
    from scipy.signal import resample_poly
    w, sr = sf.read(p, dtype='float32', always_2d=True)
    w = w.mean(axis=1)
    if sr != SR:
        g = gcd(sr, SR)
        w = resample_poly(w, SR // g, sr // g).astype('float32')
    return w / max(np.abs(w).max(), 1e-6) * 0.8


def mp3(parts, name):
    tmp = os.path.join(OUT, '_tmp.wav')
    sf.write(tmp, np.concatenate(parts), SR)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-b:a', '160k', os.path.join(OUT, name)], check=True)
    os.remove(tmp)


def main():
    os.makedirs(OUT, exist_ok=True)
    new = list(csv.DictReader(open(os.path.join(PIL, 'перевод.tsv'), encoding='utf-8'), delimiter='\t'))
    ru = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')}
    en = load_lines(A.EN)
    files, _ = A.read_pamt(A.VOICE)
    by = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    asr = P.Asr()
    gap = np.zeros(int(SR * 0.45), 'float32')
    cur_scene, new_scene, all3, notes = [], [], [], []
    for i, r in enumerate(new, 1):
        k, v = r['ключ'], r['голос']
        tag = '%02d %s' % (i, NAMES.get(v, v))
        orig = os.path.join(OUT, tag + ' 0 оригинал.wav')
        decode(by[(v + '_' + k).lower()], orig)
        cur = os.path.join(OUT, tag + ' 1 сейчас в игре.ogg')
        with open(os.path.join(G.DONE, v, k + '.ogg'), 'rb') as a, open(cur, 'wb') as b:
            b.write(a.read())
        nw = os.path.join(OUT, tag + ' 2 новый перевод.ogg')
        with open(os.path.join(NEW, v, k + '.ogg'), 'rb') as a, open(nw, 'wb') as b:
            b.write(a.read())
        heard = asr([P.load16(nw)])[0].strip()
        bad = P.judge(r['текст'], heard)
        o, c, n = mono(orig), mono(cur), mono(nw)
        cur_scene += [c, gap]
        new_scene += [n, gap]
        all3 += [o, gap, c, gap, n, np.zeros(int(SR * 1.2), 'float32')]
        notes.append('%s  (оригинал %.1f с, сейчас %.1f с, новый %.1f с)\n   EN:     %s\n   сейчас: %s\n   новый:  %s%s'
                     % (tag, len(o) / SR, len(c) / SR, len(n) / SR, clean_en(en[k][1]), G.clean_ru(ru[k]['текст']),
                        r['текст'], ('\n   Whisper [' + bad + ']: ' + heard) if bad else ''))
    mp3(cur_scene, 'сцена — сейчас.mp3')
    mp3(new_scene, 'сцена — новый перевод.mp3')
    mp3(all3, 'по репликам — оригинал, сейчас, новый.mp3')
    with open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8') as f:
        f.write('Пилот: перевод с английского под речь, сцена reeddevil_boss_2800 (Мариус, Янн, Наира, Клифф), 12.12.2026.\n'
                'Файлы: NN 0 оригинал / 1 сейчас в игре / 2 новый перевод.\n'
                'Целиком: «сцена — сейчас.mp3» и «сцена — новый перевод.mp3»; по репликам — третий mp3.\n\n')
        f.write('\n\n'.join(notes) + '\n')
    print('готово', OUT)


if __name__ == '__main__':
    main()
