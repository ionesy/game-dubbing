# -*- coding: utf-8 -*-
"""Проба клонирования: русские реплики голосом английского оригинала (XTTS v2).

Для каждой папки голоса-клон\\<голос>\\ берёт образец.wav (англ. речь
персонажа) и ru.txt (русские реплики), пишет ru-NN.wav и меряет скорость.
Запуск:  .venv-gpu\\Scripts\\python.exe дубляж\\клон.py
Лицензия модели — Coqui Public Model License, только некоммерческое
использование; принята Anatoly 18.11.2026.
"""
import glob
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('TTS_HOME', os.path.join(ROOT, 'голоса', 'xtts'))
os.environ['COQUI_TOS_AGREED'] = '1'   # лицензия принята Anatoly 18.11.2026

import soundfile as sf           # noqa: E402
import torch                     # noqa: E402
import torchaudio                # noqa: E402


def _load(path, *a, **k):
    # torchaudio 2.9+ читает звук через torchcodec, а тому на Windows нужны
    # DLL FFmpeg — их нет. Нам нужны только WAV — читаем через soundfile.
    data, sr = sf.read(str(path), dtype='float32', always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _load
from TTS.api import TTS          # noqa: E402

voices = sys.argv[1:] or sorted(os.listdir(os.path.join(ROOT, 'голоса-клон')))
t = time.time()
tts = TTS('tts_models/multilingual/multi-dataset/xtts_v2').to('cuda')
print('модель загружена за %.0f с, память видеокарты %.1f ГБ'
      % (time.time() - t, torch.cuda.memory_allocated() / 2**30), flush=True)

total_audio = total_time = 0.0
for v in voices:
    d = os.path.join(ROOT, 'голоса-клон', v)
    ref = os.path.join(d, 'образец.wav')
    lines = [l.rstrip('\n').split('\t', 1) for l in open(os.path.join(d, 'ru.txt'), encoding='utf-8') if '\t' in l]
    for i, (key, text) in enumerate(lines):
        out = os.path.join(d, 'ru-%02d.wav' % i)
        t = time.time()
        tts.tts_to_file(text=text, speaker_wav=ref, language='ru', file_path=out)
        dt = time.time() - t
        import wave
        with wave.open(out) as w:
            dur = w.getnframes() / w.getframerate()
        total_audio += dur; total_time += dt
        print('%-24s %5.1f с звука за %4.1f с  %s' % (v, dur, dt, text[:60]), flush=True)
print('ИТОГО: %.0f с речи за %.0f с работы (в %.1f раза быстрее реального времени)'
      % (total_audio, total_time, total_audio / max(total_time, 0.01)))
