# -*- coding: utf-8 -*-
"""Текст образца = то, что реально звучит в ref.wav (Whisper), если текст игры
расходится со звуком.

19.11.2026: у части голосов английский текст из 0020 не совпадает с записью
(извозчик говорит другой вариант реплики, Титан — на вымышленном языке).
Модель видит в тексте то, чего нет в звуке, и «договаривает» это по-английски
в начале русских реплик. Сходство < 0.85 — ref.txt заменяем распознанным,
прежний текст — ref-игра.txt. Список заменённых — дубляж-образцы\\текст-заменён.txt.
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
changed = []
for v in sorted(os.listdir(REFS)):
    d = os.path.join(REFS, v)
    if not os.path.exists(os.path.join(d, 'ref.txt')):
        continue
    w = P.load16(os.path.join(d, 'ref.wav'))
    f = asr.proc([w[:16000 * 29]], sampling_rate=16000, return_tensors='pt').input_features
    with torch.inference_mode():
        ids = asr.model.generate(f.to('cuda', torch.float16), language='en', task='transcribe', max_new_tokens=200)
    heard = asr.proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
    text = open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()
    sim = difflib.SequenceMatcher(None, norm(text), norm(heard), autojunk=False).ratio()
    if sim < 0.85 and heard:
        if not os.path.exists(os.path.join(d, 'ref-игра.txt')):
            os.replace(os.path.join(d, 'ref.txt'), os.path.join(d, 'ref-игра.txt'))
        open(os.path.join(d, 'ref.txt'), 'w', encoding='utf-8').write(heard)
        changed.append(v)
        print('%-30s %.2f | было: %s | стало: %s' % (v, sim, text[:50], heard[:50]), flush=True)
open(os.path.join(REFS, 'текст-заменён.txt'), 'w', encoding='utf-8').write('\n'.join(changed))
print('заменён текст образца у %d голосов' % len(changed))
