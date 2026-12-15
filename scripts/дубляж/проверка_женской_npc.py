# -*- coding: utf-8 -*-
"""Проверка озвучки «NPC к героине» (женская версия, 15.12.2026).
Каждый файл дубляж-женский\\к-героине\\звук\\<голос>\\<ключ>.ogg из списков п9 и п5 распознаём Whisper
и сравниваем с текстом прогона:
- каша    — доля лишних и пропавших букв (как у «зажёванного», ≥ 0.2) и хуже мужского дубля;
- род     — не слышно женского слова из замен («Серогривая», «могла», «права»…);
- начало / конец / обрыв — как в проверка.py.
Мужской дубль — для сравнения: распознанное из большой проверки (gpu.tsv).
Итог: дубляж-женский\\к-героине\\проверка.tsv (все строки) и плохие.tsv (только с бедой).
Стоп: дубляж-готово\\СТОП-p9-proverka."""
import csv
import difflib
import os
import re
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
import большая_проверка as B     # noqa: E402
from проверка import judge, TAIL_PEAK   # noqa: E402

WD = os.path.join(ROOT, 'дубляж-женский', 'к-героине')
SND = os.path.join(WD, 'звук')
LISTS = [os.path.join(ROOT, 'дубляж-готово', 'п5-женская-проба.tsv'),
         os.path.join(ROOT, 'дубляж-готово', 'п9-женская-npc.tsv')]
STOP = os.path.join(ROOT, 'дубляж-готово', 'СТОП-p9-proverka')
SUF = ''
if len(sys.argv) > 1:                     # свой список: python проверка_женской_npc.py <список.tsv> <метка>
    LISTS = [sys.argv[1]]
    SUF = '-' + (sys.argv[2] if len(sys.argv) > 2 else 'правки')


def letters(t):
    return re.sub(r'[^а-яa-z0-9]', '', t.lower().replace('ё', 'е'))


def junk(text, heard):
    """Доля лишних и пропавших букв относительно текста."""
    e, h = letters(text), letters(heard)
    if not e:
        return 0.0
    sm = difflib.SequenceMatcher(None, e, h, autojunk=False)
    same = sum(b.size for b in sm.get_matching_blocks())
    return ((len(e) - same) + (len(h) - same)) / len(e)


def words(t):
    return re.sub(r'[^а-я ]', ' ', t.lower().replace('ё', 'е').replace('-', '')).split()


def fem_targets(zam):
    out = []
    for part in zam.split(','):
        if '→' in part:
            w = part.split('→')[1].strip()
            if w:
                out.append(w.lower().replace('ё', 'е'))
    return out


def heard_word(target, heard_words):
    tw = target.split()
    for w in tw:                         # «могла бы» → проверяем каждое слово замены
        if len(w) < 3:
            continue
        if not any(difflib.SequenceMatcher(None, w, h).ratio() >= 0.8 for h in heard_words):
            return False
    return True


def main():
    import torch
    from transformers import pipeline
    cand = {(r['голос'], r['ключ']): r for r in
            csv.DictReader(open(os.path.join(WD, 'кандидаты.tsv'), encoding='utf-8'), delimiter='\t')}
    male = {}
    if os.path.exists(B.GPU):
        for r in B.read_tsv(B.GPU):
            if r.get('распознано'):
                male[(r['голос'], r['ключ'])] = r['распознано']
    todo, seen = [], set()
    for fn in LISTS:
        for r in csv.DictReader(open(fn, encoding='utf-8'), delimiter='\t'):
            k = (r['голос'], r['ключ'])
            p = os.path.join(SND, k[0], k[1] + '.ogg')
            if k in seen or not os.path.exists(p):
                continue
            seen.add(k)
            todo.append((k, p, r['текст']))
    asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3-turbo',
                   torch_dtype=torch.float16, device='cuda')
    out = open(os.path.join(WD, 'проверка%s.tsv' % SUF), 'w', encoding='utf-8', newline='')
    w = csv.writer(out, delimiter='\t')
    w.writerow(['голос', 'ключ', 'беда', 'каша', 'каша_муж', 'нет_слова', 'текст', 'слышно', 'было', 'слышно_муж',
                'английский'])
    bad, rows_bad, t0 = 0, [], time.time()
    print('ШКАЛА 0|распознаю %d реплик|' % len(todo), flush=True)
    for i, ((v, key), p, text) in enumerate(todo, 1):
        if os.path.exists(STOP):
            print('ШКАЛА %.1f|остановлено на %d из %d|' % (100 * i / len(todo), i, len(todo)), flush=True)
            break
        raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'],
                             capture_output=True).stdout
        a = np.frombuffer(raw, np.float32)
        h = asr(a, generate_kwargs={'language': 'ru'})['text'].strip() if len(a) else ''
        tail = float(np.abs(a[-320:]).max()) if len(a) else 0.0
        c = cand.get((v, key), {})
        was = c.get('было', '')
        hm = male.get((v, key), '')
        j = junk(text, h)
        jm = junk(was, hm) if was and hm else None
        miss = [t for t in fem_targets(c.get('замены', '')) if not heard_word(t, words(h))]
        kinds = []
        if j >= 0.2 and (jm is None or j > jm + 0.1):
            kinds.append('каша')
        if miss:
            kinds.append('род')
        jj = judge(text, h)
        if jj in ('начало', 'конец'):
            kinds.append(jj)
        if tail > TAIL_PEAK:
            kinds.append('обрыв')
        row = [v, key, ', '.join(kinds), '%.2f' % j, '' if jm is None else '%.2f' % jm, ', '.join(miss), text, h,
               was, hm, c.get('английский', '')]
        w.writerow(row)
        if kinds:
            bad += 1
            rows_bad.append(row)
        if i % 20 == 0 or i == len(todo):
            out.flush()
            el = time.time() - t0
            print('ШКАЛА %.1f|%d из %d, с замечанием %d|~%d мин' % (100 * i / len(todo), i, len(todo), bad,
                  el / i * (len(todo) - i) / 60 + 1), flush=True)
    out.close()
    rows_bad.sort(key=lambda r: (r[2], -float(r[3])))
    with open(os.path.join(WD, 'плохие%s.tsv' % SUF), 'w', encoding='utf-8', newline='') as f:
        ww = csv.writer(f, delimiter='\t')
        ww.writerow(['голос', 'ключ', 'беда', 'каша', 'каша_муж', 'нет_слова', 'текст', 'слышно', 'было',
                     'слышно_муж', 'английский'])
        ww.writerows(rows_bad)
    print('ШКАЛА 100|готово: с замечанием %d из %d|' % (bad, len(todo)), flush=True)


if __name__ == '__main__':
    main()
