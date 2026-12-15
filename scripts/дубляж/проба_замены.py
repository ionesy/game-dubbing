# -*- coding: utf-8 -*-
"""Подбор другого голоса для персонажа (20.11.2026, горожанка nhw_adult_citizen_5).

Озвучивает реплики персонажа образцами других голосов — один файл на кандидата,
фразы подряд через паузу. Итог: голоса-клон\\сравнение\\замена-<голос>\\.
Запуск: python дубляж\\проба_замены.py <голос> <ключ,ключ> <кандидат> [<кандидат> ...]
"""
import contextlib
import csv
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402
import архив as A           # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

v, keys, cands = sys.argv[1], sys.argv[2].split(','), sys.argv[3:]
rows = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
        if r['голос'] == v}
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
from ruaccent import RUAccent                                   # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
quiet = lambda *a, **k: None    # noqa: E731
tts = G.Model().load()
out = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'замена-' + v)
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out)
texts = []
for k in keys:
    t = G.clean_ru(rows[k]['текст'])
    e = by_stem.get((v + '_' + k).lower())
    texts.append((t, G.fix_vse(t, acc.process_all(t)), G.wem_seconds(e) if e else None))
for n, c in enumerate(cands, 1):
    d = os.path.join(G.REFS, c)
    rf, rt = preprocess_ref_audio_text(os.path.join(d, 'ref.wav'),
                                       open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip(),
                                       show_info=quiet)
    rlen = sf.info(rf).duration
    parts, sr = [], 24000
    for t, stressed, game in texts:
        kw = {'fix_duration': rlen + G.target_seconds(game, stressed)} if game else {}
        with contextlib.redirect_stdout(io.StringIO()):
            wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=stressed, seed=42,
                                   show_info=quiet, progress=None, **kw)
        parts += [G.trim(np.asarray(wav, dtype='float32'), sr), np.zeros(int(sr * 0.7), dtype='float32')]
    sf.write(os.path.join(out, '%02d %s.ogg' % (n, c)), np.concatenate(parts), sr, format='OGG', subtype='VORBIS')
    print('%02d %s' % (n, c), flush=True)
# нынешняя версия — для сравнения
parts = []
for k in keys:
    w, sr = sf.read(os.path.join(G.DONE, v, k + '.ogg'), dtype='float32')
    parts += [w, np.zeros(int(sr * 0.7), dtype='float32')]
sf.write(os.path.join(out, '00 нынешний.ogg'), np.concatenate(parts), sr, format='OGG', subtype='VORBIS')
open(os.path.join(out, 'тексты.txt'), 'w', encoding='utf-8-sig').write('\n'.join(t for t, _, _ in texts))
