# -*- coding: utf-8 -*-
"""Проба мягкого образца голоса до переделки всего голоса (20.11.2026).

Собирает спокойный образец средней громкости в дубляж-образцы\\<голос>\\мягкий\\
и озвучивает им указанные реплики. Рядом — нынешние версии.
Итог: голоса-клон\\сравнение\\мягкий-<голос>\\.
Запуск: python дубляж\\проба_мягкий.py <голос> <ключ> [<ключ> ...]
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
from сопоставить import load_lines      # noqa: E402
from чистый_образец import build_ref    # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

v, keys = sys.argv[1], sys.argv[2:]
rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
        if r['голос'] == v]
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
soft_dir = os.path.join(G.REFS, v, 'мягкий')
if os.path.exists(soft_dir):
    shutil.rmtree(soft_dir)
kind = build_ref(v, soft_dir, load_lines('0020'), rows, by_stem, calm=True, soft=True)
print('мягкий образец (%s): %s' % (kind, open(os.path.join(soft_dir, 'ref.txt'), encoding='utf-8').read()))
from ruaccent import RUAccent                                   # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
quiet = lambda *a, **k: None    # noqa: E731
rf, rt = preprocess_ref_audio_text(os.path.join(soft_dir, 'ref.wav'),
                                   open(os.path.join(soft_dir, 'ref.txt'), encoding='utf-8').read().strip(),
                                   show_info=quiet)
rlen = sf.info(rf).duration
tts = G.Model().load()
out = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'мягкий-' + v)
os.makedirs(out, exist_ok=True)
shutil.copy(os.path.join(soft_dir, 'ref.wav'), os.path.join(out, '00 образец мягкий (англ).wav'))
shutil.copy(os.path.join(G.REFS, v, 'ref.wav'), os.path.join(out, '00 образец нынешний (англ).wav'))
for n, k in enumerate(keys, 1):
    r = next(x for x in rows if x['ключ'] == k)
    text = G.clean_ru(r['текст'])
    stressed = G.fix_vse(text, acc.process_all(text))
    e = by_stem.get((v + '_' + k).lower())
    game = G.wem_seconds(e) if e else None
    kw = {'fix_duration': rlen + G.target_seconds(game, stressed)} if game else {}
    with contextlib.redirect_stdout(io.StringIO()):
        wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=stressed, seed=42,
                               show_info=quiet, progress=None, **kw)
    wav = G.trim(np.asarray(wav, dtype='float32'), sr)
    sf.write(os.path.join(out, '%02d мягкий.ogg' % n), wav, sr, format='OGG', subtype='VORBIS')
    shutil.copy(os.path.join(G.DONE, v, k + '.ogg'), os.path.join(out, '%02d нынешний.ogg' % n))
    print('%02d %s' % (n, text))
