# -*- coding: utf-8 -*-
"""Скан коротких реплик Дамиан без субтитров (вскрики, вздохи) — для женского Клиффа/Оонгки, 10.12.2026."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, soundfile as sf
import архив as A
from проба_правок import load_lines
from образцы_голосов import decode
import проверка as P
TMP = os.path.join(HERE, '..', 'дубляж-женский', 'междометия-скан'); os.makedirs(TMP, exist_ok=True)
asr = P.Asr(); out = []
for dlc in (0, 1):
    en = load_lines('dlc/dlc_01/0020' if dlc else '0020')
    files, _ = A.read_pamt('dlc/dlc_01/0006' if dlc else '0006')
    seen = set()
    for f in files:
        p = f['path']
        if not p.endswith('.wem'): continue
        s = p.split('/')[-1][:-4].lower()
        if not s.startswith('unique_damian_') or s in seen: continue
        seen.add(s); k = s[len('unique_damian_'):]
        t = en.get(k, ('', ''))[1]
        if t and len(t) > 12: continue
        w = os.path.join(TMP, '%d_%s.wav' % (dlc, k)); decode(f, w)
        a, sr = sf.read(w, dtype='float32')
        if a.ndim > 1: a = a.mean(1)
        d = len(a) / sr
        if d > 3.0: os.remove(w); continue
        import torchaudio.functional as F, torch
        a16 = F.resample(torch.from_numpy(a), sr, 16000).numpy()
        txt = asr([a16])[0].strip()
        out.append('%d\t%s\t%.2f\t%.3f\t%s\t%s' % (dlc, k, d, float(np.abs(a).max()), t, txt))
        print(out[-1], flush=True)
open(os.path.join(TMP, 'скан.tsv'), 'w', encoding='utf-8').write('\n'.join(out))
