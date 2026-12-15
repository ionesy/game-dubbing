# -*- coding: utf-8 -*-
"""Чистый английский образец голоса из резервных копий игры (N.paz.orig).

SynthVoice заменил звук в 0006\\N.paz на месте, оригинал — в N.paz.orig.
Для 0.paz и 1.paz размеры совпадают, смещения из нового pamt подходят
(для 2/3.paz — нет). Берём громкие фразы (сначала с «!» или «?»), 8–11 с,
с точным английским текстом из 0020. Нет клипов в 0/1.paz — берём звук
из игры как есть (может оказаться синтезом SynthVoice).
Пишет <папка>\\ref.wav и ref.txt. Только чтение файлов игры.
Запуск для пробы:  python дубляж\\чистый_образец.py unique_kliff
"""
import array
import csv
import os
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A                                  # noqa: E402
from образцы_голосов import decode, wav_seconds, OUT  # noqa: E402
from образец_f5 import clean_en                    # noqa: E402
from сопоставить import load_lines                 # noqa: E402

MAX_SEC, MIN_SEC = 11.0, 8.0
ORIG_OK = ('0.paz', '1.paz')
USE_ORIG_BACKUP = False     # True — если снова поставить мод, подменяющий звук в 0006


def rms(path):
    with wave.open(path) as w:
        a = array.array('h', w.readframes(w.getnframes()))
    a = a[::4]
    return (sum(x * x for x in a) / max(len(a), 1)) ** 0.5


def build_ref(v, d, en, rows_of_voice, by_stem, exclude=(), calm=False, soft=False):
    """Собрать d\\ref.wav + ref.txt. Возвращает 'чистый' / 'из игры' / None.
    calm=True — спокойные фразы с точкой, 4–8 с: для голосов, где модель
    договаривала хвост образца по-английски (Тростниковый Демон, 19.11.2026)."""
    max_sec, min_sec = (8.0, 4.0) if calm else (MAX_SEC, MIN_SEC)
    os.makedirs(d, exist_ok=True)
    cand = []
    for r in rows_of_voice:
        if r['ключ'] in exclude or r['ключ'] not in en:
            continue
        e = by_stem.get((v + '_' + r['ключ']).lower())
        if not e:
            continue
        t = clean_en(en[r['ключ']][1])
        if 20 <= len(t) <= 90 and t[-1:] in '.!?' and '…' not in t and '...' not in t:
            # 18.11.2026 Anatoly удалил SynthVoice и проверил файлы в Steam —
            # весь 0006 снова оригинальный (сверено с .orig), .orig не нужен
            clean = USE_ORIG_BACKUP is False or os.path.basename(e['paz']) in ORIG_OK
            cand.append((0 if clean else 1, (0 if t[-1] == '.' else 1) if calm else (0 if t[-1] in '!?' else 1), abs(len(t) - 50), id(e), e, t, clean))
    if not cand:
        return None
    cand.sort(key=lambda c: c[:4])
    use_clean = cand[0][0] == 0
    tmp = []
    for c in cand[:40]:
        e, t, clean = c[4], c[5], c[6]
        if clean != use_clean:
            break
        if clean and USE_ORIG_BACKUP:
            e = dict(e); e['paz'] += '.orig'
        dst = os.path.join(d, 'c-%02d.wav' % len(tmp))
        try:
            decode(e, dst)
        except subprocess.CalledProcessError:
            continue
        tmp.append((rms(dst), dst, t))
    if soft:
        # мягкий голос: фразы средней громкости, без криков (горожанка, 20.11.2026 —
        # из громких клипов «Верните дочь! Сожгу заживо!» вышел резкий «синтовый» голос)
        med = sorted(x[0] for x in tmp)[len(tmp) // 2] if tmp else 0
        tmp.sort(key=lambda x: abs(x[0] - med))
    else:
        tmp.sort(reverse=True)          # громкие, энергичные — первыми
    clips, texts, total = [], [], 0.0
    for _, p, t in tmp:
        s = wav_seconds(p)
        if total + s <= max_sec:
            clips.append(p); texts.append(t); total += s
        if total >= min_sec:
            break
    if not clips:
        for _, p, _ in tmp:
            os.remove(p)
        return None
    # Все клипы — к одному виду (моно, 48 кГц). Раньше клип другого формата
    # молча пропускался, а его текст оставался в ref.txt — модель «договаривала»
    # недостающую фразу по-английски в начале реплик (найдено 19.11.2026).
    import numpy as np
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    parts = []
    for c in clips:
        w, sr = sf.read(c, dtype='float32', always_2d=True)
        w = w.mean(axis=1)
        if sr != 48000:
            g = gcd(sr, 48000)
            w = resample_poly(w, 48000 // g, sr // g).astype('float32')
        parts += [w, np.zeros(int(48000 * 0.25), dtype='float32')]
    sf.write(os.path.join(d, 'ref.wav'), np.concatenate(parts), 48000, subtype='PCM_16')
    for _, p, _ in tmp:
        os.remove(p)
    with open(os.path.join(d, 'ref.txt'), 'w', encoding='utf-8') as f:
        f.write(' '.join(texts))
    return 'чистый' if use_clean else 'из игры'


def main(voices):
    en = load_lines(A.EN)
    rows = list(csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t'))
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    for v in voices:
        d = os.path.join(OUT, v)
        test = {l.split('\t')[0] for l in open(os.path.join(d, 'ru.txt'), encoding='utf-8')}
        tmp_d = os.path.join(d, 'clean-tmp')
        kind = build_ref(v, tmp_d, en, [r for r in rows if r['голос'] == v], by_stem, test)
        for ext in ('wav', 'txt'):
            os.replace(os.path.join(tmp_d, 'ref.' + ext), os.path.join(d, 'ref-clean.' + ext))
        os.rmdir(tmp_d)
        print(v, kind, open(os.path.join(d, 'ref-clean.txt'), encoding='utf-8').read())


if __name__ == '__main__':
    main(sys.argv[1:])
