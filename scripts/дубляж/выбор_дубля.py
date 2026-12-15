# -*- coding: utf-8 -*-
"""Выбор лучшего дубля из все_дубли.py (женская версия, 15.12.2026).
Для каждой реплики списка: все <ключ>.<вид>-<seed>.ogg в папке дублей → Whisper → годен, если
женское слово слышно и тембр к нынешнему ≥ 0.85 (из подбор.tsv папки дублей); из годных — меньше каши.
Лучший копируется в звук\\<голос>\\<ключ>.ogg (прежний там — в Корзине с меткой .до-1512 уже лежит).
  python выбор_дубля.py <список.tsv> <папка дублей> [--применить]
Итог: <папка дублей>\\выбор.tsv"""
import csv
import glob
import os
import re
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import проверка_женской_npc as Z    # noqa: E402

SIM = 0.85


def sims(folder):
    """(голос, ключ) → {(вид, seed): тембр к нынешнему} из подбор.tsv."""
    out = {}
    p = os.path.join(folder, 'подбор.tsv')
    if not os.path.exists(p):
        return out
    for line in open(p, encoding='utf-8'):
        parts = line.rstrip('\n').split('\t')
        if len(parts) < 3:
            continue
        v, k, info = parts[0], parts[1], '\t'.join(parts[2:])
        d = out.setdefault((v, k), {})
        for m in re.finditer(r'→?([^\s;/→]+)/(\d+)[^;]*?к нынешнему ([\d.]+)', info):
            d[(m.group(1), int(m.group(2)))] = float(m.group(3))
    return out


def main():
    import torch
    from transformers import pipeline
    lst, folder = sys.argv[1], sys.argv[2]
    apply = '--применить' in sys.argv
    cand = {(r['голос'], r['ключ']): r for r in
            csv.DictReader(open(os.path.join(Z.WD, 'кандидаты.tsv'), encoding='utf-8'), delimiter='\t')}
    tim = sims(folder)
    asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3-turbo',
                   torch_dtype=torch.float16, device='cuda')
    rows = []
    for r in csv.DictReader(open(lst, encoding='utf-8'), delimiter='\t'):
        v, k, text = r['голос'], r['ключ'], r['текст']
        targets = Z.fem_targets(cand.get((v, k), {}).get('замены', ''))
        best = None
        for p in sorted(glob.glob(os.path.join(folder, v, glob.escape(k) + '.*-*.ogg'))):
            m = re.match(r'.*\.([^.]+)-(\d+)\.ogg$', p)
            kind, seed = m.group(1), int(m.group(2))
            raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'],
                                 capture_output=True).stdout
            a = np.frombuffer(raw, np.float32)
            h = asr(a, generate_kwargs={'language': 'ru'})['text'].strip() if len(a) else ''
            j = Z.junk(text, h)
            miss = [t for t in targets if not Z.heard_word(t, Z.words(h))]
            s = tim.get((v, k), {}).get((kind, seed))
            ok = not miss and j < 0.2 and (s is None or s >= SIM)
            key = (0 if ok else 1, len(miss), round(j, 2), -(s or 0))
            if best is None or key < best[0]:
                best = (key, p, h, j, miss, s, ok)
        if best is None:
            rows.append([v, k, 'нет дублей', '', '', '', text, ''])
            continue
        _, p, h, j, miss, s, ok = best
        rows.append([v, k, 'годен' if ok else 'лучший из плохих', os.path.basename(p), '%.2f' % j,
                     '' if s is None else '%.2f' % s, text, h])
        if apply and ok:
            dst = os.path.join(Z.SND, v, k + '.ogg')
            shutil.copyfile(p, dst)
        print(rows[-1][2], '|', text[:50], '||', h[:50], flush=True)
    with open(os.path.join(folder, 'выбор.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['голос', 'ключ', 'итог', 'дубль', 'каша', 'тембр', 'текст', 'слышно'])
        w.writerows(rows)
    print('годных %d из %d' % (sum(r[2] == 'годен' for r in rows), len(rows)))


if __name__ == '__main__':
    main()
