# -*- coding: utf-8 -*-
"""Солдатка nhw_adult_soldier_2 «А почему я слышу об этом только сейчас?!» (27.11.2026).

Anatoly: дубляж хриплый, сильно отличается от оригинала. Подбор ушёл в общий образец
персонажа — все дубли по реплике вышли писклявыми. Пробуем:
  A, B  общий образец, собранный из фраз средней громкости (soft) — seed 42 / 7
        (прежний собран из самых громких — у солдат это крики, отсюда хрип)
  C, D, E  образец — оригинал реплики, другие seed (2024, 123, 777)
  F, G  склейка с другими спокойными фразами солдатки
Папка голоса-клон\\сравнение\\солдатка\\. В игру не пишет.
"""
import contextlib
import csv
import io
import os
import shutil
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
from чистый_образец import build_ref, rms         # noqa: E402

V, K = 'nhw_adult_soldier_2', 'aidialogstringinfo_affinity_high_51849'
OUT = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'солдатка')
TMP = os.path.join(OUT, '_tmp')


def main():
    os.makedirs(TMP, exist_ok=True)
    en = load_lines(A.EN)
    rows = list(csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t'))
    rv = [r for r in rows if r['голос'] == V]
    ru = {r['ключ']: r for r in rv}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    orig = os.path.join(OUT, '00 оригинал.wav')
    decode(by_stem[(V + '_' + K).lower()], orig)
    shutil.copyfile(os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'женские голоса', '03 солдатка — дубляж.ogg'),
                    os.path.join(OUT, '01 было (хриплый).ogg'))
    soft = os.path.join(TMP, 'soft')
    print('мягкий образец:', build_ref(V, soft, en, rv, by_stem, soft=True), flush=True)
    calm = []
    for r in rv:
        if r['ключ'] == K or r['ключ'] not in en:
            continue
        t = clean_en(en[r['ключ']][1])
        e = by_stem.get((V + '_' + r['ключ']).lower())
        if e and t.endswith('.') and 15 <= len(t) <= 70 and '...' not in t:
            p = os.path.join(TMP, 'c%d.wav' % len(calm))
            decode(e, p)
            if 2.5 <= wav_seconds(p) <= 4.5:
                calm.append((rms(p), p, t))
            if len(calm) >= 12:
                break
    calm.sort()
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
    f_orig = S.f0_file(orig)
    notes = ['оригинал %.0f Гц' % f_orig]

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

    soft_txt = open(os.path.join(soft, 'ref.txt'), encoding='utf-8').read().strip()
    plan = [('A', os.path.join(soft, 'ref.wav'), soft_txt, 42, 'мягкий общий образец'),
            ('B', os.path.join(soft, 'ref.wav'), soft_txt, 7, 'мягкий общий образец, другой дубль'),
            ('C', orig, en_text, 2024, 'по реплике, дубль 3'),
            ('D', orig, en_text, 123, 'по реплике, дубль 4'),
            ('E', orig, en_text, 777, 'по реплике, дубль 5')]
    for n, (tag, (_, p, t)) in enumerate(zip('FG', [calm[0], calm[-1]] if len(calm) > 1 else calm)):
        g = os.path.join(TMP, 'g%d.wav' % n)
        G.glue(p, orig, g)
        plan.append((tag, g, t + ' ' + en_text, 42, 'склейка с %s фразой' % ('тихой' if n == 0 else 'громкой')))
    for tag, ref, rt, seed, what in plan:
        f = make(ref, rt, seed, os.path.join(OUT, '%s %s.wav' % (tag, what)))
        notes.append('%s %s — %.0f Гц' % (tag, what, f))
        print(notes[-1], flush=True)
    shutil.rmtree(TMP)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('Солдатка: «%s» (EN: %s)\n\n%s\n' % (text, en_text, '\n'.join(notes)))


if __name__ == '__main__':
    main()
