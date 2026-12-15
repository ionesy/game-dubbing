# -*- coding: utf-8 -*-
"""Переделывает плохие реплики из дубляж-готово\\проверка.tsv и проверяет снова.

Обрыв / съеденный конец — больше времени (×1,25, ×1,5).
Английское начало / чужой текст — другой seed и чуть меньше времени
(лишнее время модель заполняет бормотанием образца).
Каждую попытку распознаём Whisper'ом; первая чистая — в дело, иначе лучшая.
Итог: дубляж-готово\\исправлено.tsv (ключ, голос, было, стало, попытка).
Запуск: python дубляж\\исправить.py [--N 50]
"""
import contextlib
import csv
import io
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402  (подменяет torchaudio.load, pycrfsuite)
import проверка as P        # noqa: E402
import архив as A           # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

ATTEMPTS = {
    'обрыв': [(1.25, 42), (1.5, 42), (1.5, 7)],
    'конец': [(1.25, 42), (1.5, 42), (1.5, 7)],
    'начало': [(0.9, 7), (0.85, 13), (1.0, 99)],
    'текст': [(1.0, 7), (0.9, 13), (1.2, 99)],
}
SEVERITY = {'': 0, 'обрыв': 1, 'конец': 1.5, 'текст': 2, 'начало': 3}
FIXED = os.path.join(G.DONE, 'исправлено.tsv')
STAGE = 'Исправление плохих реплик'


def stage(name, text):
    """Строка для окна «Дубляж — статус» (дубляж-готово\\этапы\\*.txt)."""
    d = os.path.join(G.DONE, 'этапы')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + '.txt'), 'w', encoding='utf-8') as f:
        f.write(text + '\nобновлено ' + time.strftime('%H:%M:%S'))


def main():
    global FIXED
    limit = int(sys.argv[sys.argv.index('--N') + 1]) if '--N' in sys.argv else 0
    report = P.REPORT
    if '--англ' in sys.argv:        # второй круг: отчёт проверки на английский, свой список сделанного
        import проверка_англ as E
        report, FIXED = E.REPORT, os.path.join(G.DONE, 'исправлено-англ.tsv')
    bad = list(csv.DictReader(open(report, encoding='utf-8'), delimiter='\t'))
    done_fix = set()
    if os.path.exists(FIXED):
        done_fix = {r['голос'] + '/' + r['ключ'] for r in csv.DictReader(open(FIXED, encoding='utf-8'), delimiter='\t')}
    bad = [b for b in bad if b['голос'] + '/' + b['ключ'] not in done_fix]
    global STAGE
    if '--доля' in sys.argv:        # «--доля 1/2» — параллельные копии берут каждая свою часть
        i, n_parts = map(int, sys.argv[sys.argv.index('--доля') + 1].split('/'))
        import zlib   # делим по ключу, а не по номеру — список между перезапусками меняется
        bad = [b for b in bad if zlib.crc32((b['голос'] + b['ключ']).encode()) % n_parts == i - 1]
        STAGE = 'Исправление плохих реплик (часть %d из %d)' % (i, n_parts)
    if '--голос' in sys.argv:
        only = sys.argv[sys.argv.index('--голос') + 1]
        bad = [b for b in bad if b['голос'] == only]
    if limit:
        bad = bad[:limit]
    rows = {r['голос'] + '/' + r['ключ']: r for r in
            csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')}
    print('исправить: %d' % len(bad), flush=True)
    while G.game_running():         # до загрузки моделей — не занимать видеокарту при игре
        stage(STAGE, 'ПАУЗА: запущена игра, жду её закрытия')
        time.sleep(15)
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
    refs = {}
    new_file = not os.path.exists(FIXED)
    out = open(FIXED, 'a', encoding='utf-8', newline='')
    wr = csv.writer(out, delimiter='\t')
    if new_file:
        wr.writerow(['ключ', 'голос', 'было', 'стало', 'попытка'])
    stat = {'исправлено': 0, 'лучше': 0, 'не вышло': 0}
    t0 = time.time()
    load = float(os.environ.get('DUB_LOAD', '1'))   # доля времени работы видеокарты (20.11.2026)
    tb = None
    for n, b in enumerate(bad, 1):
        if tb is not None and load < 1:
            time.sleep((time.time() - tb) * (1 / load - 1))
        tb = time.time()
        if n % 10 == 1 and G.game_running():
            # игра запущена — освобождаем видеокарту и ждём (19.11.2026: без этого риск краша)
            stage(STAGE, 'ПАУЗА: запущена игра. Сделано %d из %d' % (n - 1, len(bad)))
            tts, asr = None, None
            import gc
            import torch
            gc.collect(); torch.cuda.empty_cache()
            while G.game_running():
                time.sleep(15)
            tts, asr = G.Model().load(), P.Asr()
        v, key = b['голос'], b['ключ']
        r = rows.get(v + '/' + key)
        e = by_stem.get((v + '_' + key).lower())
        if not r or not e:
            continue
        if v not in refs:
            d = os.path.join(G.REFS, v)
            rf, rt = preprocess_ref_audio_text(os.path.join(d, 'ref.wav'),
                                               open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip(),
                                               show_info=quiet)
            refs = {v: (rf, rt, sf.info(rf).duration)}      # держим один — память
        rf, rt, rlen = refs[v]
        text = G.clean_ru(r['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        game = G.wem_seconds(e)
        base = G.target_seconds(game, stressed) if game else None
        best = (SEVERITY.get(b['беда'], 2), None, b['беда'], 0)
        for i, (scale, seed) in enumerate(ATTEMPTS.get(b['беда'], ATTEMPTS['текст']), 1):
            kw = {'fix_duration': rlen + base * scale} if base else {}
            with contextlib.redirect_stdout(io.StringIO()):
                wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=stressed, seed=seed,
                                       show_info=quiet, progress=None, **kw)
            wav = G.trim(np.asarray(wav, dtype='float32'), sr)
            import torchaudio.functional as F
            import torch
            w16 = F.resample(torch.from_numpy(wav), sr, 16000).numpy()
            j = P.verdict(text, asr([w16])[0], P.tail_peak(wav, sr))
            if not j:
                # Whisper по-русски «переводит» английский кусок — слушаем начало без подсказки
                import проверка_англ as E
                h = E.first_half_text(asr, [w16])[0]
                # латиница, похожая на транслит русского, — это русская речь (20.11.2026)
                import язык_начала as L
                if E.is_english(h) and L.translit_sim(h, text) < 0.7:
                    j = 'начало'
            if SEVERITY.get(j, 2) < best[0]:
                best = (SEVERITY.get(j, 2), (wav, sr), j, i)
            if not j:
                break
        if best[1] is not None:
            wav, sr = best[1]
            dst = os.path.join(G.DONE, v, key + '.ogg')
            sf.write(dst + '.part', wav, sr, format='OGG', subtype='VORBIS')
            os.replace(dst + '.part', dst)
        stat['исправлено' if best[2] == '' else ('лучше' if best[1] is not None else 'не вышло')] += 1
        wr.writerow([key, v, b['беда'], best[2] or 'ок', best[3]])
        out.flush()
        if n % 10 == 0 or n == len(bad):
            stage(STAGE, '%d из %d (%.0f%%), осталось ~%.0f мин\n%s' % (
                n, len(bad), 100.0 * n / len(bad), (len(bad) - n) * (time.time() - t0) / n / 60, stat))
        if n % 100 == 0 or n == len(bad):
            sp = (time.time() - t0) / n
            print('%5d / %d  %s  %.1f с/шт, осталось ~%.0f мин' % (n, len(bad), stat, sp, (len(bad) - n) * sp / 60),
                  flush=True)
    print('итог:', stat)


if __name__ == '__main__':
    main()
