# -*- coding: utf-8 -*-
"""Сверяет звук образца каждого голоса с его текстом (Whisper по-английски).

Если в ref.wav нет фраз, которые есть в ref.txt (ошибка сборки до 19.11.2026),
модель «договаривает» их по-английски. Печатает голоса с расхождением
и пишет их в дубляж-образцы\\несовпадение.txt.
"""
import difflib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import проверка as P        # noqa: E402
import torch                # noqa: E402

REFS = os.path.join(os.path.dirname(HERE), 'дубляж-образцы')


def norm(t):
    return re.sub(r'[^a-z]', '', t.lower())


asr = P.Asr()
bad = []
voices = sorted(v for v in os.listdir(REFS) if os.path.exists(os.path.join(REFS, v, 'ref.txt')))
for v in voices:
    w = P.load16(os.path.join(REFS, v, 'ref.wav'))
    f = asr.proc([w[:16000 * 29]], sampling_rate=16000, return_tensors='pt').input_features
    with torch.inference_mode():
        ids = asr.model.generate(f.to('cuda', torch.float16), language='en', task='transcribe', max_new_tokens=200)
    heard = asr.proc.batch_decode(ids, skip_special_tokens=True)[0]
    text = open(os.path.join(REFS, v, 'ref.txt'), encoding='utf-8').read()
    a, b = norm(text), norm(heard)
    ratio = len(b) / max(len(a), 1)
    sim = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    if ratio < 0.8 or sim < 0.7:
        bad.append(v)
        print('%-34s слышно %.0f%% текста, сходство %.2f' % (v, 100 * ratio, sim), flush=True)
open(os.path.join(REFS, 'несовпадение.txt'), 'w', encoding='utf-8').write('\n'.join(bad))
print('голосов: %d, с расхождением: %d' % (len(voices), len(bad)))
