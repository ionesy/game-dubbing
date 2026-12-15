# -*- coding: utf-8 -*-
"""Проба «по реплике» с подбором дубля по тембру и концу (25–27.11.2026).

Те же 15 фраз. Правила — в подбор.py. Файлы в одной папке
голоса-клон\\сравнение\\интонация-4\\: 0 оригинал, 2 первая проба, 6 четвёртая проба; в тексты.txt — какие дубли пробовались и почему. В игру не пишет.
Запуск: .venv-gpu\\Scripts\\python.exe дубляж\\проба_тембра.py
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
import генератор as G           # noqa: E402
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import архив as A               # noqa: E402
import проверка as P            # noqa: E402
import подбор as S              # noqa: E402
import проба_интонации as PI    # noqa: E402
from образцы_голосов import decode, wav_seconds   # noqa: E402
from образец_f5 import clean_en                   # noqa: E402
from сопоставить import load_lines                # noqa: E402
from проба_моделей import LINES, NAMES            # noqa: E402

CMP = os.path.join(G.ROOT, 'голоса-клон', 'сравнение')
OUT = os.path.join(CMP, 'интонация-4')
TMP = os.path.join(OUT, '_tmp')
PI.TMP = TMP
MARGIN = 0.25
# (образец, seed, запас времени)
CANDS = [('реплика', 42, 0), ('реплика', 42, MARGIN), ('реплика', 7, 0), ('склейка', 42, 0), ('персонаж', 42, 0)]
MULTS = (1.0, 1.15, 1.3)


def clips(v, key, rows, en, by_stem, want, n=12):
    """До n фраз персонажа 1,5–4,5 с: (путь, текст, F0, громкость)."""
    got = []
    for r in rows:
        if r['голос'] != v or r['ключ'] == key or r['ключ'] not in en:
            continue
        t = clean_en(en[r['ключ']][1])
        if not (t.endswith(want) and 15 <= len(t) <= 70 and '...' not in t and '…' not in t):
            continue
        e = by_stem.get((v + '_' + r['ключ']).lower())
        if not e:
            continue
        p = os.path.join(TMP, 'k%s%d.wav' % ('!' == want and 'g' or 's', len(got)))
        decode(e, p)
        if 1.5 <= wav_seconds(p) <= 4.5:
            got.append((p, t, S.f0_file(p), PI.rms(p)))
        if len(got) >= n:
            break
    return got


def main():
    while G.game_running():
        print('Запущена игра — жду', flush=True)
        time.sleep(15)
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

    def take(ref_wav, ref_txt, stressed, text, game, seed, margin, dst):
        ref_file, ref_text = preprocess_ref_audio_text(ref_wav, ref_txt, show_info=quiet)
        ref_len = sf.info(ref_file).duration
        fixed = ''
        for mult in MULTS:
            with contextlib.redirect_stdout(io.StringIO()):
                raw, sr, spec = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=stressed, seed=seed,
                                          show_info=quiet, progress=None,
                                          fix_duration=ref_len + (G.target_seconds(game, stressed) + margin) * mult)
            raw = np.asarray(raw, dtype='float32')
            if S.no_room(raw, sr):      # не договорил — дописываем только конец
                for add in (0.4, 0.7):
                    r2 = S.extend_end(tts, ref_file, ref_text, stressed, raw, sr, spec, seed, add=add)
                    if r2 is None:
                        break
                    raw, spec = np.asarray(r2[0], dtype='float32'), r2[1]
                    if not S.no_room(raw, sr):
                        fixed = ' дописан конец'
                        break
            out = S.no_room(raw, sr) or S.ran_out(raw, sr)
            if not out:
                break
        wav = S.trim(raw, sr)
        sf.write(dst, wav, sr)
        w16, tail = P.load16(dst, True)
        heard = asr([w16])[0].strip()
        return P.verdict(text, heard, tail), heard, S.f0(wav, sr), S.split(wav, sr), mult, out, fixed

    for i, (v, k) in enumerate(LINES):
        name = '%02d %s' % (i + 1, NAMES[v])
        e = by_stem[(v + '_' + k).lower()]
        orig = os.path.join(OUT, name + ' — 0 оригинал.wav')
        decode(e, orig)
        shutil.copyfile(os.path.join(CMP, 'интонация', name + ' — 2 по реплике.wav'),
                        os.path.join(OUT, name + ' — 2 первая проба.wav'))
        calm = clips(v, k, rows, en, by_stem, '.')
        f_spk = float(np.median([c[2] for c in calm if c[2]])) if calm else 0.0
        f_orig = S.f0_file(orig)
        shout = bool(f_spk and f_orig > 1.6 * f_spk)
        text = G.clean_ru(ru[k]['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        en_text = clean_en(en[k][1])
        game = sf.info(orig).duration
        t0 = time.time()
        best, notes = None, []
        for n, (kind, seed, margin) in enumerate(CANDS):
            if kind == 'склейка':
                if game > 7:
                    continue
                if shout:       # крик — с громкой фразой того же регистра
                    pool = [c for c in clips(v, k, rows, en, by_stem, '!') if c[2]]
                    pool.sort(key=lambda c: abs(np.log(c[2] / f_orig)))
                else:           # спокойная средней громкости
                    pool = sorted([c for c in calm if 2.5 <= wav_seconds(c[0])], key=lambda c: c[3])
                    pool = pool[len(pool) // 2:] if pool else []
                if not pool:
                    continue
                cp, ct = pool[0][0], pool[0][1]
                glued = os.path.join(TMP, 'glued.wav')
                sf.write(glued, np.concatenate([PI.mono48(cp), np.zeros(int(PI.SR * 0.25), 'float32'),
                                                PI.mono48(orig)]), PI.SR)
                ref, rt = glued, ct + ' ' + en_text
                kind += ' (%s «%s»)' % ('громкая' if shout else 'спокойная', ct)
            elif kind == 'персонаж':
                d = os.path.join(G.REFS, v)
                ref, rt = os.path.join(d, 'ref.wav'), open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()
            else:
                ref, rt = orig, en_text
            dst = os.path.join(TMP, 'cand%d.wav' % n)
            bad, heard, f, sp, mult, out, fixed = take(ref, rt, stressed, text, game, seed, margin, dst)
            hi = S.too_high(f, f_orig, f_spk)
            two = sp > S.SPLIT_MAX
            score = hi + (1.0 if bad else 0) + (0.5 if out else 0) + (1.0 if two else 0)
            notes.append('%s, seed %d%s: %.0f Гц%s%s%s%s%s, «%s»' % (
                kind, seed, ', запас %.2f с' % margin if margin else '', f,
                ' ВЫСОКО +%.0f%%' % (hi * 100) if hi else '', ' ДВА ГОЛОСА (×%.1f)' % sp if two else '',
                ' длина×%.2f' % mult if mult > 1 else '', fixed, (' ' + bad) if bad else '', heard))
            if best is None or score < best[0]:
                best = (score, dst, n)
            if score == 0:
                break
        shutil.copyfile(best[1], os.path.join(OUT, name + ' — 6 четвёртая проба.wav'))
        notes[best[2]] = '→ ' + notes[best[2]]
        print('%s  %.0f с  оригинал %.0f Гц, обычно %.0f Гц%s; дублей %d' % (
            name, time.time() - t0, f_orig, f_spk, ', крик' if shout else '', len(notes)), flush=True)
        report.append((name, en_text, text, f_orig, f_spk, shout, notes))
        for f_ in os.listdir(TMP):
            os.remove(os.path.join(TMP, f_))
    os.rmdir(TMP)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('У каждой фразы: 0 оригинал, 2 первая проба, 6 четвёртая проба.\n'
                'Дубли — что пробовалось по порядку, стрелка — какой взят. ВЫСОКО — голос задран;\n'
                'ДВА ГОЛОСА — начало и конец разной высоты; дописан конец — модель не договорила,\n'
                'последние доли секунды нарисованы заново, остальное не тронуто; длина× — не помогло, фраза длиннее.\n\n')
        for name, e_t, t, fo, fs, sh, notes in report:
            f.write('%s  (оригинал %.0f Гц, обычно %.0f Гц%s)\n  EN: %s\n  RU: %s\n%s\n\n' % (
                name, fo, fs, ', крик' if sh else '', e_t, t, '\n'.join('  ' + x for x in notes)))


if __name__ == '__main__':
    main()
