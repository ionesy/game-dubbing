# -*- coding: utf-8 -*-
"""F5-TTS Russian с длиной фразы, как у реплики в игре.

F5 сама считает длину по байтам UTF-8: русская буква = 2 байта, а текст
образца английский — речь выходит вдвое медленнее. Поэтому задаём
fix_duration = длина образца (после подготовки) + длина игрового клипа.
Для голоса-клон\\<голос>\\: ref.wav, ref.txt, ru-ударения.txt, game-NN.wav.
Пишет f5fix-NN.wav.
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
    data, sr = sf.read(str(path), dtype='float32', always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _load
from f5_tts.api import F5TTS                                  # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402


def sec(p):
    with wave.open(p) as w:
        return w.getnframes() / w.getframerate()


CLON = os.path.join(ROOT, 'голоса-клон')
CKPT = os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base_v4_winter', 'model_212000.safetensors')
VOCAB = os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base', 'vocab.txt')
TEMPO = float(os.environ.get('TEMPO', '1.0'))   # >1 — быстрее оригинала
REF = os.environ.get('REF', 'ref')               # ref-clean — чистый образец из .orig
PREFIX = os.environ.get('PREFIX', 'f5fix')

voices = sys.argv[1:] or sorted(d for d in os.listdir(CLON) if os.path.isfile(os.path.join(CLON, d, 'ref.txt')))
tts = F5TTS(model='F5TTS_v1_Base', ckpt_file=CKPT, vocab_file=VOCAB, device='cuda')
for v in voices:
    d = os.path.join(CLON, v)
    ref_file, ref_text = preprocess_ref_audio_text(os.path.join(d, REF + '.wav'),
                                                   open(os.path.join(d, REF + '.txt'), encoding='utf-8').read().strip(),
                                                   show_info=lambda *a, **k: None)
    ref_len = sf.info(ref_file).duration
    lines = [l.strip() for l in open(os.path.join(d, 'ru-ударения.txt'), encoding='utf-8') if l.strip()]
    for i, text in enumerate(lines):
        game = os.path.join(d, 'game-%02d.wav' % i)
        # запас, чтобы конец фразы не обрубало: +10% к игровой длине,
        # не меньше 14 букв/с и +0,6 с на каждое многоточие (модель делает паузу)
        letters = sum(c.isalpha() for c in text)
        pauses = text.count('...') + text.count('…')
        target = max(sec(game) * 1.1, sec(game) + 0.5 * pauses, letters / 14 + 0.6 * pauses) / TEMPO
        out = os.path.join(d, '%s-%02d.wav' % (PREFIX, i))
        t = time.time()
        tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=text, file_wave=out, seed=42,
                  fix_duration=ref_len + target, show_info=lambda *a, **k: None)
        print('%-22s игра %4.1f с -> вышло %4.1f с (за %.1f с)  %s' %
              (v, sec(game), sec(out), time.time() - t, text[:50]), flush=True)
