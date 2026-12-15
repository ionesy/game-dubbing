# -*- coding: utf-8 -*-
"""Зажёванный текст (14.12.2026, Anatoly: титан «Ты заставил меня…» — в начале каша).
Берёт реплики, где распознанное в большой проверке (gpu.tsv) расходится с текстом (сходство < 0.75),
заново распознаёт НЫНЕШНИЙ звук из дубляж-готово (после правок 12–14.12 многое уже переозвучено)
и пишет, что всё ещё расходится:  дубляж-готово\зажёванное\итог.tsv
  python перепроверка_текста.py [порог=0.75]"""
import csv
import difflib
import os
import re
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402

OUT = os.path.join(B.DONE, 'зажёванное')
STOP = os.path.join(B.DONE, 'СТОП-zazhevannoe')
TH = float(sys.argv[1]) if len(sys.argv) > 1 else 0.75


def norm(s):
    return re.sub(r'[^а-я ]', '', s.lower().replace('ё', 'е')).split()


def sim(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def kind(heard, text):
    a, b = norm(heard), norm(text)
    if not a:
        return 'тишина'
    if a[:1] != b[:1] and sim(' '.join(a[1:]), ' '.join(b[1:])) > 0.8:
        return 'каша в начале'
    if a[:1] != b[:1] and sim(' '.join(a), ' '.join(b[1:])) > 0.8:
        return 'проглочено начало'
    if a[-1:] != b[-1:] and sim(' '.join(a[:-1]), ' '.join(b[:-1])) > 0.8:
        return 'конец'
    return 'другое'


def main():
    import torch
    from transformers import pipeline
    fix = {(r['голос'], r['ключ']): r['текст'] for r in
           csv.DictReader(open(os.path.join(HERE, 'текст-правки.tsv'), encoding='utf-8'), delimiter='\t')}
    lst = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    todo = []
    for r in B.read_tsv(B.GPU):
        k = (r['голос'], r['ключ'])
        if k not in lst or r.get('ошибка') or not r['распознано']:
            continue
        t = fix.get(k, lst[k]['текст'])
        if not t or t == '-' or len(norm(t)) < 3:
            continue
        if sim(r['распознано'], t) < TH and os.path.exists(os.path.join(B.DONE, k[0], k[1] + '.ogg')):
            todo.append((k, t, lst[k].get('английский', '')))
    os.makedirs(OUT, exist_ok=True)
    asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3-turbo',
                   torch_dtype=torch.float16, device='cuda')
    rows, t0 = [], time.time()
    print('ШКАЛА 0|распознаю %d реплик|' % len(todo), flush=True)
    for i, ((v, key), t, en) in enumerate(todo, 1):
        if os.path.exists(STOP):
            break
        raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', os.path.join(B.DONE, v, key + '.ogg'),
                              '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout
        h = asr(np.frombuffer(raw, np.float32), generate_kwargs={'language': 'ru'})['text'].strip()
        s = sim(h, t)
        if s < TH:
            rows.append([v, key, '%.2f' % s, kind(h, t), t, h, en])
        if i % 20 == 0:
            el = time.time() - t0
            print('ШКАЛА %.1f|%d из %d, расходится %d|~%d мин' % (100 * i / len(todo), i, len(todo), len(rows),
                  el / i * (len(todo) - i) / 60 + 1), flush=True)
    rows.sort(key=lambda x: (x[3], float(x[2])))
    with open(os.path.join(OUT, 'итог.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['голос', 'ключ', 'сходство', 'вид', 'текст', 'слышно', 'английский'])
        w.writerows(rows)
    print('ШКАЛА 100|готово: расходится %d из %d|' % (len(rows), len(todo)), flush=True)


if __name__ == '__main__':
    main()
