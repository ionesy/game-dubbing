# -*- coding: utf-8 -*-
"""Прослушка «NPC к героине» (15.12.2026): все реплики с замечанием из проверка.tsv + несколько случайных хороших.
NN — 0 оригинал.wav / 1 было (мужской, сейчас в моде).ogg / 2 стало (женский).ogg + список.txt.
  python прослушка_женской_npc.py <папка прослушки> [случайных=8]"""
import csv
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402

WD = os.path.join(ROOT, 'дубляж-женский', 'к-героине')


def main():
    out = sys.argv[1]
    n_good = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    meta = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    chk = sys.argv[3] if len(sys.argv) > 3 else 'проверка.tsv'
    rows = list(csv.DictReader(open(os.path.join(WD, chk), encoding='utf-8'), delimiter='\t'))
    if len(sys.argv) > 4:                 # все строки списка правок, «было» — из Корзины
        bad, n_good = rows, 0
    else:
        bad = [r for r in rows if r['беда']]
    good = [r for r in rows if not r['беда']]
    random.Random(15).shuffle(good)
    voices = {r['голос'] for r in bad}
    extra = []
    for r in good:
        if len(extra) >= n_good:
            break
        if r['голос'] not in voices:
            extra.append(r)
            voices.add(r['голос'])
    os.makedirs(out, exist_ok=True)
    lines = []
    for i, r in enumerate(bad + extra, 1):
        v, k = r['голос'], r['ключ']
        orig = meta.get((v, k), {}).get('оригинал')
        if orig:
            subprocess.run([B.VGM, '-o', os.path.join(out, '%02d — 0 оригинал.wav' % i), orig],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        prev = os.path.join(r'D:\Claude\Корзина\до-правки\женский-npc', v, k + '.до-1512.ogg')
        was = prev if len(sys.argv) > 4 and os.path.exists(prev) else os.path.join(B.DONE, v, k + '.ogg')
        for src, name in ((was, '1 было'),
                          (os.path.join(WD, 'звук', v, k + '.ogg'), '2 стало')):
            if os.path.exists(src):
                with open(src, 'rb') as a, open(os.path.join(out, '%02d — %s.ogg' % (i, name)), 'wb') as b:
                    b.write(a.read())
        why = ('замечание: ' + r['беда'] + (' (не слышно «%s»)' % r['нет_слова'] if r['нет_слова'] else '')) \
            if r['беда'] else 'без замечаний (случайная)'
        lines.append('%02d  %s  %s\n    англ.:  %s\n    было:   %s\n    стало:  %s\n    Whisper слышит: %s\n    %s\n' % (
            i, v, k, r['английский'], r['было'], r['текст'], r['слышно'], why))
    with open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8-sig') as f:
        f.write('Женская версия: NPC обращаются к героине.\n'
                '0 оригинал — английский, 1 было — прежний женский дубль (если не было — мужской из мода), 2 стало — к героине.\n'
                + ('01–%02d — где проверка нашла замечание, %02d–%02d — случайные без замечаний.\n'
                   % (len(bad), len(bad) + 1, len(bad) + len(extra)) if extra else '')
                + 'Напиши номера, где «стало» плохо.\n\n')
        f.write('\n'.join(lines))
    print('готово', len(bad) + len(extra), out)


if __name__ == '__main__':
    main()
