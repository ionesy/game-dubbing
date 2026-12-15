# -*- coding: utf-8 -*-
"""Крик Клиффа «В атаку! В живых никого не оставлять.» — середина между вариантами (27.11.2026).

Anatoly: первая проба (образец = оригинал-крик) — кричит, но голос высокий, не его;
четвёртая (общий образец персонажа) — слишком спокойно. Нужно среднее. Пробуем:
  A, B  образец — громкая фраза Клиффа средней высоты (между обычным голосом и криком), seed 42 / 7
  C, D  образец — оригинал-крик, опущенный на 4 полутона (тембр сохранён), seed 42 / 7
  E     образец — оригинал-крик, опущенный на 4 полутона вместе с тембром (голос гуще)
  F, G  готовая первая проба, опущенная на 3 / 5 полутонов (тембр сохранён)
Сдвиг тона — ffmpeg rubberband. Папка голоса-клон\\сравнение\\крик Клиффа\\. В игру не пишет.
"""
import contextlib
import csv
import io
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import архив as A               # noqa: E402
import подбор as S              # noqa: E402
from образцы_голосов import decode, wav_seconds   # noqa: E402
from образец_f5 import clean_en                   # noqa: E402
from сопоставить import load_lines                # noqa: E402
from проба_моделей import LINES                   # noqa: E402

CMP = os.path.join(G.ROOT, 'голоса-клон', 'сравнение')
OUT = os.path.join(CMP, 'крик Клиффа')
TMP = os.path.join(OUT, '_tmp')
V, K = LINES[0]


def shift(src, dst, semitones, formant=True):
    r = 2 ** (semitones / 12)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af',
                    'rubberband=pitch=%.4f:formant=%s' % (r, 'preserved' if formant else 'shifted'), dst], check=True)


def main():
    os.makedirs(TMP, exist_ok=True)
    en = load_lines(A.EN)
    rows = list(csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t'))
    ru = {r['ключ']: r for r in rows}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    old = os.path.join(CMP, 'интонация-4')
    for a, b in (('0 оригинал', '0 оригинал'), ('2 первая проба', '1 первая проба (высоко)'),
                 ('6 четвёртая проба', '2 четвёртая проба (спокойно)')):
        shutil.copyfile(os.path.join(old, '01 Клифф — %s.wav' % a), os.path.join(OUT, '01 Клифф — %s.wav' % b))
    orig = os.path.join(TMP, 'orig.wav')
    decode(by_stem[(V + '_' + K).lower()], orig)
    f_orig = S.f0_file(orig)

    # громкие фразы Клиффа: «!», 1,5–4,5 с; берём ту, что по высоте посередине
    loud = []
    for r in rows:
        if r['голос'] != V or r['ключ'] == K or r['ключ'] not in en:
            continue
        t = clean_en(en[r['ключ']][1])
        e = by_stem.get((V + '_' + r['ключ']).lower())
        if not (e and t.endswith('!') and 10 <= len(t) <= 70 and '...' not in t):
            continue
        p = os.path.join(TMP, 'l%d.wav' % len(loud))
        decode(e, p)
        if 1.5 <= wav_seconds(p) <= 4.5:
            loud.append((S.f0_file(p), p, t))
        if len(loud) >= 40:
            break
    mid = (f_orig * 109) ** 0.5            # посередине (в полутонах) между обычным ~109 Гц и криком
    loud.sort(key=lambda c: abs(np.log(c[0] / mid)) if c[0] else 9)
    lf, lp, lt = loud[0]
    print('громкие фразы: %d, взята %.0f Гц «%s» (цель %.0f Гц, крик %.0f Гц)' % (len(loud), lf, lt, mid, f_orig), flush=True)

    low_p = os.path.join(TMP, 'low_p.wav'); shift(orig, low_p, -4, True)
    low_s = os.path.join(TMP, 'low_s.wav'); shift(orig, low_s, -4, False)
    en_text = clean_en(en[K][1])
    text = G.clean_ru(ru[K]['текст'])
    from ruaccent import RUAccent
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    stressed = G.fix_vse(text, acc.process_all(text))
    tts = G.Model().load()
    quiet = lambda *a, **k: None    # noqa: E731
    game = sf.info(orig).duration
    notes = ['громкая фраза для A/B: «%s», %.0f Гц' % (lt, lf)]

    def make(ref, rt, seed, dst):
        rf, rtt = preprocess_ref_audio_text(ref, rt, show_info=quiet)
        with contextlib.redirect_stdout(io.StringIO()):
            raw, sr, spec = tts.infer(ref_file=rf, ref_text=rtt, gen_text=stressed, seed=seed, show_info=quiet,
                                      progress=None, fix_duration=sf.info(rf).duration + G.target_seconds(game, stressed))
        raw = np.asarray(raw, dtype='float32')
        for add in (0.4, 0.7):
            if not S.no_room(raw, sr):
                break
            r2 = S.extend_end(tts, rf, rtt, stressed, raw, sr, spec, seed, add=add)
            if r2 is None:
                break
            raw, spec = np.asarray(r2[0], dtype='float32'), r2[1]
        wav = S.trim(raw, sr)
        sf.write(dst, wav, sr)
        return S.f0(wav, sr)

    for tag, ref, rt, seed, what in (
            ('A', lp, lt, 42, 'образец — громкая фраза Клиффа'),
            ('B', lp, lt, 7, 'образец — громкая фраза Клиффа, другой дубль'),
            ('C', low_p, en_text, 42, 'образец — оригинал ниже на 4 полутона'),
            ('D', low_p, en_text, 7, 'образец — оригинал ниже на 4 полутона, другой дубль'),
            ('E', low_s, en_text, 42, 'образец — оригинал ниже на 4 полутона, голос гуще')):
        dst = os.path.join(OUT, '01 Клифф — %s %s.wav' % (tag, what.replace('образец — ', '')))
        f = make(ref, rt, seed, dst)
        notes.append('%s: %s — %.0f Гц' % (tag, what, f))
        print(notes[-1], flush=True)
    first = os.path.join(old, '01 Клифф — 2 первая проба.wav')
    for tag, st in (('F', -3), ('G', -5)):
        dst = os.path.join(OUT, '01 Клифф — %s первая проба ниже на %d полутона.wav' % (tag, -st)
                           if -st < 5 else '01 Клифф — %s первая проба ниже на %d полутонов.wav' % (tag, -st))
        shift(first, dst, st, True)
        notes.append('%s: первая проба ниже на %d — %.0f Гц' % (tag, -st, S.f0_file(dst)))
        print(notes[-1], flush=True)
    for f_ in os.listdir(TMP):
        os.remove(os.path.join(TMP, f_))
    os.rmdir(TMP)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('Клифф: «В атаку! В живых никого не оставлять.» (EN: %s)\n'
                'Высота голоса: обычно у Клиффа ~109 Гц, оригинал-крик %.0f Гц.\n'
                '0 оригинал, 1 первая проба (высоко), 2 четвёртая проба (спокойно), дальше — средние варианты:\n\n%s\n'
                % (en_text, f_orig, '\n'.join(notes)))


if __name__ == '__main__':
    main()
