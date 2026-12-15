# -*- coding: utf-8 -*-
"""Добивка сомнительных «английских начал» (20.11.2026).

Берёт из дубляж-готово\\начало-108.tsv реплики, где латиница Whisper'а не похожа
на транслит русского текста (сходство < 0.7) — там правда может звучать английский.
До 8 попыток (seed, длина); лучшая — где начало ближе всего к русскому тексту
и общая проверка чистая. Прежние версии и новые — в голоса-клон\\сравнение\\добивка\\.
"""
import contextlib
import csv
import io
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402
import проверка as P        # noqa: E402
import архив as A           # noqa: E402
import язык_начала as L     # noqa: E402
from проверка_англ import first_half_text, is_english   # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

ATTEMPTS = [(0.9, 7), (0.85, 13), (1.0, 99), (0.8, 21), (0.95, 123), (0.9, 555), (1.05, 2024), (0.85, 31337)]
CMP = os.path.join(os.path.dirname(HERE), 'голоса-клон', 'сравнение', 'добивка')


def main():
    src = list(csv.DictReader(open(os.path.join(P.DONE, 'начало-108.tsv'), encoding='utf-8'), delimiter='\t'))
    todo = [r for r in src if float(r['транслит']) < 0.7 and not re.search(r'[A-Za-z]', r['текст'])]
    print('добить: %d' % len(todo), flush=True)
    rows = {r['голос'] + '/' + r['ключ']: r for r in
            csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    from ruaccent import RUAccent
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    import torch
    import torchaudio.functional as F
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    asr = P.Asr()
    quiet = lambda *a, **k: None    # noqa: E731
    os.makedirs(CMP, exist_ok=True)
    load = float(os.environ.get('DUB_LOAD', '1'))
    log = csv.writer(open(os.path.join(P.DONE, 'добивка.tsv'), 'w', encoding='utf-8', newline=''), delimiter='\t')
    log.writerow(['№', 'голос', 'ключ', 'было_сходство', 'стало_сходство', 'попытка', 'распознано', 'текст'])
    lst = []
    for n, b in enumerate(todo, 1):
        tb = time.time()
        v, key = b['голос'], b['ключ']
        r, e = rows[v + '/' + key], by_stem.get((v + '_' + key).lower())
        d = os.path.join(G.REFS, v)
        rf, rt = preprocess_ref_audio_text(os.path.join(d, 'ref.wav'),
                                           open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip(),
                                           show_info=quiet)
        rlen = sf.info(rf).duration
        text = G.clean_ru(r['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        game = G.wem_seconds(e) if e else None
        base = G.target_seconds(game, stressed) if game else None
        best = (float(b['транслит']), None, 0, b['распознано'])
        for i, (scale, seed) in enumerate(ATTEMPTS, 1):
            kw = {'fix_duration': rlen + base * scale} if base else {}
            with contextlib.redirect_stdout(io.StringIO()):
                wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=stressed, seed=seed,
                                       show_info=quiet, progress=None, **kw)
            wav = G.trim(np.asarray(wav, dtype='float32'), sr)
            w16 = F.resample(torch.from_numpy(wav), sr, 16000).numpy()
            if P.verdict(text, asr([w16])[0], P.tail_peak(wav, sr)):
                continue                        # обрыв / конец / чужой текст — не берём
            h = first_half_text(asr, [w16])[0].strip()
            s = 1.0 if not is_english(h) else L.translit_sim(h, text)
            if s > best[0]:
                best = (s, (wav, sr), i, h)
            if s >= 0.85:
                break
        dst = os.path.join(G.DONE, v, key + '.ogg')
        tag = '%02d %s' % (n, v)
        shutil.copy(dst, os.path.join(CMP, tag + ' - было.ogg'))
        if best[1] is not None:
            wav, sr = best[1]
            sf.write(dst + '.part', wav, sr, format='OGG', subtype='VORBIS')
            os.replace(dst + '.part', dst)
            shutil.copy(dst, os.path.join(CMP, tag + ' - стало.ogg'))
        log.writerow([n, v, key, b['транслит'], '%.2f' % best[0], best[2] or 'оставлено', best[3], text])
        lst.append('%02d %s: %s%s' % (n, v, text, '' if best[1] is not None else '  (лучше не вышло, оставлено)'))
        print('%2d/%d %-28s %.2f → %.2f  %s' % (n, len(todo), v, float(b['транслит']), best[0], best[3][:40]), flush=True)
        if load < 1:
            time.sleep((time.time() - tb) * (1 / load - 1))
    open(os.path.join(CMP, 'тексты.txt'), 'w', encoding='utf-8-sig').write('\n'.join(lst))


if __name__ == '__main__':
    main()
