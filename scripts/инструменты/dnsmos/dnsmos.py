# -*- coding: utf-8 -*-
"""DNSMOS (Microsoft, DNS-Challenge) — оценка естественности речи без эталона, 1–5 (03.12.2026).
Модели — рядом (sig_bak_ovr.onnx, model_v8.onnx). score(путь) → dict(sig, bak, ovr, p808)."""
import os
import numpy as np
import soundfile as sf
import librosa
import onnxruntime as ort

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 16000
LEN = int(9.01 * SR)
_s = ort.InferenceSession(os.path.join(HERE, 'sig_bak_ovr.onnx'), providers=['CPUExecutionProvider'])
_p = ort.InferenceSession(os.path.join(HERE, 'model_v8.onnx'), providers=['CPUExecutionProvider'])
P_SIG = np.poly1d([-0.08397278, 1.22083953, 0.0052439])
P_BAK = np.poly1d([-0.13166888, 1.60915514, -0.39604546])
P_OVR = np.poly1d([-0.06766283, 1.11546468, 0.04602535])


def _mel(a):
    m = librosa.feature.melspectrogram(y=a, sr=SR, n_fft=321, hop_length=160, n_mels=120)
    return ((librosa.power_to_db(m, ref=np.max) + 40) / 40).T


def score_wave(w, sr):
    if w.ndim > 1:
        w = w.mean(1)
    a = librosa.resample(w.astype('float32'), orig_sr=sr, target_sr=SR) if sr != SR else w.astype('float32')
    if not len(a):
        return None
    while len(a) < LEN:
        a = np.append(a, a)
    n = int(np.floor(len(a) / SR) - 9.01) + 1
    r = []
    for i in range(max(n, 1)):
        seg = a[i * SR:i * SR + LEN]
        if len(seg) < LEN:
            continue
        sig, bak, ovr = _s.run(None, {'input_1': seg[np.newaxis, :]})[0][0]
        p808 = _p.run(None, {'input_1': _mel(seg[:-160]).astype('float32')[np.newaxis]})[0][0][0]
        r.append((P_SIG(sig), P_BAK(bak), P_OVR(ovr), p808))
    r = np.mean(r, 0)
    return dict(sig=float(r[0]), bak=float(r[1]), ovr=float(r[2]), p808=float(r[3]))


def score(path):
    w, sr = sf.read(path, dtype='float32')
    return score_wave(w, sr)
