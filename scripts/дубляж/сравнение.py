# -*- coding: utf-8 -*-
"""Те же русские реплики двумя F5-моделями с ударениями RUAccent.

Для голоса-клон\\<голос>\\: ref.wav + ref.txt (образец), ru.txt (реплики).
Пишет espeech-NN.wav и f5ru-NN.wav, ударения — ru-ударения.txt.
Запуск:  .venv-gpu\\Scripts\\python.exe дубляж\\сравнение.py
"""
import os
import sys
import time
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))

import soundfile as sf      # noqa: E402
import torch                # noqa: E402
import torchaudio           # noqa: E402


def _load(path, *a, **k):
    # torchcodec на Windows без DLL FFmpeg не работает — читаем WAV сами
    data, sr = sf.read(str(path), dtype='float32', always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _load

import pycrfsuite                # noqa: E402

import tempfile                 # noqa: E402
ASCII_TMP = os.path.join(tempfile.gettempdir(), 'cd-voice-tmp')   # латиница: pycrfsuite не открывает кириллицу


class _Tagger(pycrfsuite.Tagger):
    # pycrfsuite (внутри RUAccent) не открывает пути с кириллицей —
    # копируем его модель в латинскую папку и открываем оттуда
    def open(self, path, *a, **k):
        if not str(path).isascii():
            import shutil
            os.makedirs(ASCII_TMP, exist_ok=True)
            dst = os.path.join(ASCII_TMP, os.path.basename(path))
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(path):
                shutil.copyfile(path, dst)
            path = dst
        return super().open(path, *a, **k)


pycrfsuite.Tagger = _Tagger

from f5_tts.api import F5TTS     # noqa: E402
from ruaccent import RUAccent    # noqa: E402

MODELS = {
    'espeech': (os.path.join(ROOT, 'голоса', 'espeech', 'espeech_tts_rlv2.pt'),
                os.path.join(ROOT, 'голоса', 'espeech', 'vocab.txt')),
    'f5ru': (os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base_v4_winter', 'model_212000.safetensors'),
             os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base', 'vocab.txt')),
}
CLON = os.path.join(ROOT, 'голоса-клон')
voices = sorted(d for d in os.listdir(CLON) if os.path.isfile(os.path.join(CLON, d, 'ref.txt')))

t = time.time()
acc = RUAccent()
acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
print('RUAccent загружен за %.0f с' % (time.time() - t), flush=True)
jobs = []
for v in voices:
    d = os.path.join(CLON, v)
    lines = [l.rstrip('\n').split('\t', 1)[1] for l in open(os.path.join(d, 'ru.txt'), encoding='utf-8') if '\t' in l]
    stressed = [acc.process_all(x) for x in lines]
    with open(os.path.join(d, 'ru-ударения.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(stressed) + '\n')
    ref_text = open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()
    jobs.append((v, d, ref_text, stressed))
    print(v, '|', stressed[0], flush=True)
del acc

for name, (ckpt, vocab) in MODELS.items():
    t = time.time()
    tts = F5TTS(model='F5TTS_v1_Base', ckpt_file=ckpt, vocab_file=vocab, device='cuda')
    print('\n== %s загружена за %.0f с, видеопамять %.1f ГБ' %
          (name, time.time() - t, torch.cuda.memory_allocated() / 2**30), flush=True)
    sa = st = 0.0
    for v, d, ref_text, stressed in jobs:
        for i, text in enumerate(stressed):
            out = os.path.join(d, '%s-%02d.wav' % (name, i))
            t = time.time()
            tts.infer(ref_file=os.path.join(d, 'ref.wav'), ref_text=ref_text, gen_text=text,
                      file_wave=out, seed=42, show_info=lambda *a, **k: None)
            dt = time.time() - t
            with wave.open(out) as w:
                dur = w.getnframes() / w.getframerate()
            sa += dur; st += dt
            print('  %-22s %4.1f с за %4.1f с  %s' % (v, dur, dt, text[:55]), flush=True)
    print('  ИТОГО %s: %.0f с речи за %.0f с (x%.1f)' % (name, sa, st, sa / max(st, .01)), flush=True)
    del tts
    torch.cuda.empty_cache()
