# -*- coding: utf-8 -*-
"""Прослушка после «тот же голос» (14.12.2026): NN — 0 оригинал / 1 было / 2 стало + список.txt.
  python прослушка_тот_же_голос.py <список.tsv> <папка с новыми> <папка прослушки> [N]
Если рядом с новыми есть подбор.tsv (цель «высота») — берёт реплики, где высота сдвинулась к оригиналу
сильнее всего (по одной на голос), и добавляет немного случайных для честности."""
import csv
import os
import random
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402


def pick_info(path):
    info = {}
    if not os.path.exists(path):
        return info
    for line in open(path, encoding='utf-8'):
        parts = line.rstrip('\n').split('\t')
        if len(parts) < 3:
            continue
        v, k, s = parts[0], parts[1], parts[2]
        m = re.match(r'оригинал (\d+)Гц', s)
        if not m:
            continue
        orig = int(m.group(1))
        cur = new = None
        for c in s.split('; ')[1:]:
            h = re.search(r'высота (\d+)', c)
            if not h:
                continue
            h = int(h.group(1))
            if 'к нынешнему 1.00' in c and cur is None:
                cur = h
            if c.startswith('→'):
                new = h
        info[(v, k)] = (orig, cur, new, 'крик' in s.split(';')[0], 'ни один дубль не близок' in s)
    return info


def main():
    items = list(csv.DictReader(open(sys.argv[1], encoding='utf-8'), delimiter='\t'))
    new_dir, out = sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 24
    meta = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    info = pick_info(os.path.join(new_dir, 'подбор.tsv'))
    have = [(r['голос'], r['ключ']) for r in items
            if os.path.exists(os.path.join(new_dir, r['голос'], r['ключ'] + '.ogg'))
            and os.path.exists(os.path.join(B.DONE, r['голос'], r['ключ'] + '.ogg'))
            and meta.get((r['голос'], r['ключ']), {}).get('оригинал')]

    def gain(vk):
        o, c, w, _, _ = info.get(vk, (0, None, None, 0, 0))
        if not o or c is None or w is None:
            return 0
        return abs(c - o) - abs(w - o)

    chosen, voices = [], set()
    for vk in sorted(have, key=gain, reverse=True):
        if len(chosen) >= n * 2 // 3:
            break
        if vk[0] not in voices and gain(vk) > 0:
            chosen.append(vk)
            voices.add(vk[0])
    rest = [vk for vk in have if vk not in chosen and vk[0] not in voices]
    random.Random(14).shuffle(rest)
    for vk in rest:
        if len(chosen) >= n:
            break
        if vk[0] not in voices:
            chosen.append(vk)
            voices.add(vk[0])

    os.makedirs(out, exist_ok=True)
    lines = []
    for i, (v, k) in enumerate(chosen, 1):
        r = meta[(v, k)]
        subprocess.run([B.VGM, '-o', os.path.join(out, '%02d — 0 оригинал.wav' % i), r['оригинал']],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for src, name in ((os.path.join(B.DONE, v, k + '.ogg'), '1 было'),
                          (os.path.join(new_dir, v, k + '.ogg'), '2 стало')):
            with open(src, 'rb') as a, open(os.path.join(out, '%02d — %s.ogg' % (i, name)), 'wb') as b:
                b.write(a.read())
        o, c, w, cry, far = info.get((v, k), (0, None, None, False, False))
        note = ''
        if o:
            note = '   высота: оригинал %d Гц, было ~%s, стало ~%s%s%s' % (
                o, c if c is not None else '?', w if w is not None else '?',
                ', крик' if cry else '', ', тембр мог сместиться' if far else '')
        lines.append('%02d  %s  %s\n    англ.: %s\n    рус.:  %s\n%s\n' % (
            i, v, k, r.get('английский', ''), r.get('текст', ''), note))
    with open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8-sig') as f:
        f.write('0 оригинал — английский, 1 было — сейчас в моде, 2 стало — новая попытка тем же голосом.\n'
                'Напиши номера, где «стало» хуже — их оставлю как было.\n\n')
        f.write('\n'.join(lines))
    print('готово', len(chosen), out)


if __name__ == '__main__':
    main()
