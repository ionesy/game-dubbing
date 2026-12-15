# -*- coding: utf-8 -*-
"""Проба: голоса с «металлом» — как сейчас и с образцом другого голоса (20.11.2026).

По каждому голосу 2 реплики длиннее 2 с: «сейчас» (готовая) и «новый» (образец донора).
Итог: голоса-клон\\сравнение\\металл\\.
Запуск: python дубляж\\проба_голос1.py <донор> <голос> [<голос> ...]
"""
import contextlib
import csv
import io
import os
import random
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402
import архив as A           # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

donor, voices = sys.argv[1], sys.argv[2:]
rows = list(csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t'))
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
from ruaccent import RUAccent                                   # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
quiet = lambda *a, **k: None    # noqa: E731
tts = G.Model().load()
d = os.path.join(G.REFS, donor)
rf, rt = preprocess_ref_audio_text(os.path.join(d, 'ref.wav'),
                                   open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip(), show_info=quiet)
rlen = sf.info(rf).duration
out = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'металл')
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out)
random.seed(5)
lst = []
for n, v in enumerate(voices, 1):
    mine = [r for r in rows if r['голос'] == v and os.path.exists(os.path.join(G.DONE, v, r['ключ'] + '.ogg'))
            and 30 <= len(G.clean_ru(r['текст'])) <= 90]
    pick = random.sample(mine, min(2, len(mine)))
    now, new, sr = [], [], 24000
    for r in pick:
        w, sr0 = sf.read(os.path.join(G.DONE, v, r['ключ'] + '.ogg'), dtype='float32')
        now += [w, np.zeros(int(sr0 * 0.7), dtype='float32')]
        t = G.clean_ru(r['текст'])
        s = G.fix_vse(t, acc.process_all(t))
        e = by_stem.get((v + '_' + r['ключ']).lower())
        game = G.wem_seconds(e) if e else None
        kw = {'fix_duration': rlen + G.target_seconds(game, s)} if game else {}
        with contextlib.redirect_stdout(io.StringIO()):
            wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=s, seed=42, show_info=quiet, progress=None, **kw)
        new += [G.trim(np.asarray(wav, dtype='float32'), sr), np.zeros(int(sr * 0.7), dtype='float32')]
        lst.append('%02d %s: %s' % (n, v, t))
    sf.write(os.path.join(out, '%02d %s - сейчас.ogg' % (n, v)), np.concatenate(now), sr0, format='OGG', subtype='VORBIS')
    sf.write(os.path.join(out, '%02d %s - голос 1.ogg' % (n, v)), np.concatenate(new), sr, format='OGG', subtype='VORBIS')
    print('%02d %s' % (n, v), flush=True)
open(os.path.join(out, 'тексты.txt'), 'w', encoding='utf-8-sig').write('\n'.join(lst))
