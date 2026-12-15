# -*- coding: utf-8 -*-
"""Варианты одной реплики разными seed / текстом — для поиска лечения артефактов.
Запуск: python дубляж\\проба_фразы.py <голос> <начало текста реплики>
Пишет голоса-клон\\сравнение\\проба-<голос>\\*.mp3
"""
import contextlib
import csv
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G       # noqa: E402
import архив as A           # noqa: E402
import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402

voice, start = sys.argv[1], sys.argv[2]
row = next(r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
           if r['голос'] == voice and r['текст'].startswith(start))
files, _ = A.read_pamt('0006')
e = next(f for f in files if f['path'].endswith('.wem')
         and f['path'].split('/')[-1][:-4].lower() == (voice + '_' + row['ключ']).lower())
game = G.wem_seconds(e)
from ruaccent import RUAccent                                   # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
ref_dir = os.path.join(G.REFS, voice)
quiet = lambda *a, **k: None    # noqa: E731
ref_file, ref_text = preprocess_ref_audio_text(os.path.join(ref_dir, 'ref.wav'),
                                               open(os.path.join(ref_dir, 'ref.txt'), encoding='utf-8').read().strip(),
                                               show_info=quiet)
ref_len = sf.info(ref_file).duration
tts = G.Model().load()
out = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'проба-' + voice)
os.makedirs(out, exist_ok=True)
text = G.clean_ru(row['текст'])
variants = [('seed%d' % s, text, s) for s in (42, 1, 2, 3, 4)]
for name, t, seed in variants:
    st = acc.process_all(t)
    with contextlib.redirect_stdout(io.StringIO()):
        wav, sr, _ = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=st, seed=seed, show_info=quiet,
                               progress=None, fix_duration=ref_len + G.target_seconds(game, st))
    wav = G.trim(np.asarray(wav, dtype='float32'), sr)
    w = os.path.join(out, name + '.wav')
    sf.write(w, wav, sr)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', w, '-q:a', '3', w[:-4] + '.mp3'], check=True)
    os.remove(w)
    print(name, '|', st)
