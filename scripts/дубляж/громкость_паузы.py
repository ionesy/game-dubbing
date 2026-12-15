# -*- coding: utf-8 -*-
"""Громкость и долгие паузы — правка готового файла, без переозвучки (голос не меняется; 12.12.2026).

Громкость: разница с оригиналом подтягивается к обычной для этого голоса (медиана по большой проверке),
если ушла больше чем на 4 дБ. Паузы: тишина внутри фразы дольше 1 с сжимается до 0,4 с — только если
в тексте нет «...», «…», «—» (там пауза уместна; Anatoly: «в некоторых фразах пауза уместна»).
  python громкость_паузы.py <громкость|паузы> <список голос/ключ> <папка> [--на-место]"""
import collections
import os
import shutil
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402
import проверка as P              # noqa: E402

TRASH = os.path.join(r'D:\Claude\Корзина', 'громкость-паузы')


def voice_dl():
    by = collections.defaultdict(list)
    for r in B.read_tsv(B.SOUND):
        if not r.get('ошибка') and B._f(r['громкость']) is not None and B._f(r['громкость_ориг']) is not None:
            by[r['голос']].append(B._f(r['громкость']) - B._f(r['громкость_ориг']))
    return {v: float(np.median(x)) for v, x in by.items() if len(x) >= 8}


def fix_gain(w, sr, path, v, snd, dl):
    s = snd.get((v, os.path.basename(path)[:-4]))
    if not s or v not in dl or B._f(s['громкость_ориг']) is None:
        return None, ''
    loud = B._speech_stats(P.load16(path))[0]
    d = loud - B._f(s['громкость_ориг'])
    g = dl[v] - d
    # только поднимать тихие: опущенная громкая (проба 04, «Яви нам своё величие») стала хуже — Anatoly 12.12.2026
    if g <= 4:
        return None, ''
    out = w * 10 ** (g / 20)
    pk = float(np.abs(out).max())
    if pk > 0.97:
        out *= 0.97 / pk
    real = 20 * np.log10(max(float(np.abs(out).max()), 1e-9) / max(float(np.abs(w).max()), 1e-9))
    return out, '%+.0f дБ' % real


def fix_pauses(w, sr, text):
    if '...' in text or '…' in text or '—' in text:
        return None, 'в тексте пауза уместна'
    hop = int(sr * 0.02)
    mono = w if w.ndim == 1 else w.mean(1)
    n = len(mono) // hop
    rms = np.sqrt((mono[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)
    on = rms > rms.max() * 10 ** (-35 / 20)
    idx = np.where(on)[0]
    if not len(idx):
        return None, ''
    cuts, start = [], None
    for i in range(idx[0], idx[-1] + 1):
        if not on[i] and start is None:
            start = i
        elif on[i] and start is not None:
            if (i - start) * 0.02 > 1.0:
                cuts.append((start, i))
            start = None
    if not cuts:
        return None, ''
    keep = int(0.4 / 0.02)
    parts, prev = [], 0
    for a, b in cuts:
        mid = a + keep // 2
        parts.append(w[prev * hop:mid * hop])
        prev = b - keep // 2
    parts.append(w[prev * hop:])
    fade = int(sr * 0.01)
    for p in parts[1:]:
        p[:fade] *= np.linspace(0, 1, fade)[:, None] if p.ndim > 1 else np.linspace(0, 1, fade)
    return np.concatenate(parts), 'пауз сжато %d' % len(cuts)


def main():
    mode, lst, out = sys.argv[1], sys.argv[2], sys.argv[3]
    in_place = '--на-место' in sys.argv
    items = [l.strip().split('/', 1) for l in open(lst, encoding='utf-8') if '/' in l]
    info = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    snd = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.SOUND) if not r.get('ошибка')} if mode == 'громкость' else {}
    dl = voice_dl() if mode == 'громкость' else {}
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, mode + '.tsv'), 'a', encoding='utf-8')
    ok = 0
    for v, k in items:
        src = os.path.join(B.DONE, v, k + '.ogg')
        if not os.path.exists(src):
            continue
        w, sr = sf.read(src, dtype='float32')
        if mode == 'громкость':
            new, why = fix_gain(w, sr, src, v, snd, dl)
        else:
            new, why = fix_pauses(w.copy(), sr, info[(v, k)]['текст'])
        log.write('%s\t%s\t%s\t%s\n' % (v, k, 'да' if new is not None else '', why))
        if new is None:
            continue
        ok += 1
        if in_place:
            os.makedirs(os.path.join(TRASH, v), exist_ok=True)
            shutil.copyfile(src, os.path.join(TRASH, v, k + '.до-%s.ogg' % mode))
            sf.write(src + '.part', new, sr, format='OGG', subtype='VORBIS')
            os.replace(src + '.part', src)
        else:
            sf.write(os.path.join(out, '%s__%s.ogg' % (v, k)), new, sr, format='OGG', subtype='VORBIS')
    log.close()
    print('%s: исправлено %d из %d' % (mode, ok, len(items)))


if __name__ == '__main__':
    main()
