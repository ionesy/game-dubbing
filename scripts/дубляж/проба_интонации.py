# -*- coding: utf-8 -*-
"""Проба F5 с образцом каждой фразы своей (25.11.2026).

Anatoly: интонация режет слух — образец персонажа собран из самых громких фраз, и
все реплики звучат одинаково напористо. Здесь образец — английский оригинал этой же
реплики (из копии оригинал-англ\\, не из архива игры). Варианты:
  0 оригинал        — английский
  1 сейчас в игре   — F5, образец персонажа
  2 по реплике      — F5, образец = оригинал этой реплики
  3 склейка         — F5, образец = спокойная фраза того же персонажа + оригинал реплики
                      (короткой фразе мало материала — тембр держится за счёт первой части)
Обрыв конца: после озвучки — распознавание (Whisper); беда → ещё попытка длиннее
(×1,15, ×1,3) с другим seed, всего до трёх.
Файлы — отдельно, в одной папке: голоса-клон\\сравнение\\интонация\\. В игру не пишет.
Запуск: .venv-gpu\\Scripts\\python.exe дубляж\\проба_интонации.py
"""
import contextlib
import csv
import io
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402  (HF_HOME, RUAccent-заплатки, F5)
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import архив as A               # noqa: E402
import проверка as P            # noqa: E402
from образцы_голосов import decode, wav_seconds   # noqa: E402
from образец_f5 import clean_en                   # noqa: E402
from сопоставить import load_lines                # noqa: E402
from чистый_образец import rms                    # noqa: E402
from проба_моделей import LINES, NAMES            # noqa: E402

OUT = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'интонация')
TMP = os.path.join(OUT, '_tmp')
TRIES = [(1.0, 42), (1.15, 7), (1.3, 2024)]
SR = 48000


def mono48(path):
    from math import gcd
    from scipy.signal import resample_poly
    w, sr = sf.read(path, dtype='float32', always_2d=True)
    w = w.mean(axis=1)
    if sr != SR:
        g = gcd(sr, SR)
        w = resample_poly(w, SR // g, sr // g).astype('float32')
    return w


def calm_clip(v, key, rows, en, by_stem):
    """Спокойная фраза персонажа 2,5–4,5 с с точкой, средней громкости."""
    cand = []
    for r in rows:
        if r['голос'] != v or r['ключ'] == key or r['ключ'] not in en:
            continue
        t = clean_en(en[r['ключ']][1])
        e = by_stem.get((v + '_' + r['ключ']).lower())
        if e and t.endswith('.') and 25 <= len(t) <= 70 and '...' not in t and '…' not in t:
            cand.append((e, t))
    got = []
    for e, t in cand[:60]:
        p = os.path.join(TMP, 'c%d.wav' % len(got))
        decode(e, p)
        if 2.5 <= wav_seconds(p) <= 4.5:
            got.append((rms(p), p, t))
        if len(got) >= 12:
            break
    if not got:
        return None, None
    got.sort()
    _, p, t = got[len(got) // 2]
    return p, t


def main():
    if G.game_running():
        print('Запущена игра — жду, пока закроется', flush=True)
        while G.game_running():         # видеокарта — игре
            time.sleep(15)
        print('игра закрыта — начинаю', flush=True)
    os.makedirs(TMP, exist_ok=True)
    en = load_lines(A.EN)
    rows = list(csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t'))
    ru = {r['ключ']: r for r in rows}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    from ruaccent import RUAccent
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    asr = P.Asr()
    quiet = lambda *a, **k: None    # noqa: E731
    report = []

    def make(ref_wav, ref_txt, stressed, text, game, dst):
        ref_file, ref_text = preprocess_ref_audio_text(ref_wav, ref_txt, show_info=quiet)
        ref_len = sf.info(ref_file).duration
        notes = []
        for n, (mult, seed) in enumerate(TRIES, 1):
            with contextlib.redirect_stdout(io.StringIO()):
                wav, sr, _ = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=stressed, seed=seed,
                                       show_info=quiet, progress=None,
                                       fix_duration=ref_len + G.target_seconds(game, stressed) * mult)
            wav = G.trim(np.asarray(wav, dtype='float32'), sr)
            sf.write(dst, wav, sr)
            w16, tail = P.load16(dst, True)
            heard = asr([w16])[0].strip()
            v = P.verdict(text, heard, tail)
            notes.append('попытка %d: %s («%s»)' % (n, v or 'ок', heard))
            if not v:
                break
        return notes

    for i, (v, k) in enumerate(LINES):
        name = '%02d %s' % (i + 1, NAMES[v])
        e = by_stem[(v + '_' + k).lower()]
        orig = os.path.join(OUT, name + ' — 0 оригинал.wav')
        decode(e, orig)
        shutil.copyfile(os.path.join(G.DONE, v, k + '.ogg'), os.path.join(OUT, name + ' — 1 сейчас в игре.ogg'))
        text = G.clean_ru(ru[k]['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        en_text = clean_en(en[k][1])
        game = sf.info(orig).duration
        t0 = time.time()
        n2 = make(orig, en_text, stressed, text, game, os.path.join(OUT, name + ' — 2 по реплике.wav'))
        calm, calm_t = calm_clip(v, k, rows, en, by_stem)
        n3 = ['нет спокойной фразы']
        if calm and game <= 7:
            glued = os.path.join(TMP, 'glued.wav')
            sf.write(glued, np.concatenate([mono48(calm), np.zeros(int(SR * 0.25), 'float32'), mono48(orig)]), SR)
            n3 = make(glued, calm_t + ' ' + en_text, stressed, text, game, os.path.join(OUT, name + ' — 3 склейка.wav'))
            n3.insert(0, 'спокойная фраза: «%s»' % calm_t)
        print('%s  %.0f с  2:%s  3:%s' % (name, time.time() - t0, n2[-1][:40], n3[-1][:40]), flush=True)
        report.append((name, en_text, text, stressed, game, n2, n3))
        for f in os.listdir(TMP):
            os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('У каждой фразы: 0 оригинал (английский), 1 сейчас в игре, 2 по реплике '
                '(образец — оригинал этой фразы), 3 склейка (спокойная фраза персонажа + оригинал этой фразы).\n'
                'Проверка — распознавание речи; «конец»/«обрыв» — фраза переозвучена длиннее, до 3 попыток.\n\n')
        for name, e_t, t, s, g, n2, n3 in report:
            f.write('%s  (оригинал %.1f с)\n  EN: %s\n  RU: %s\n  ударения: %s\n  2 по реплике: %s\n  3 склейка: %s\n\n' % (
                name, g, e_t, t, s, '; '.join(n2), '; '.join(n3)))


if __name__ == '__main__':
    main()
