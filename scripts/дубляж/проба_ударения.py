# -*- coding: utf-8 -*-
"""Варианты одной реплики с разной записью ударного слова — когда модель не слушается «+»
(20.11.2026: «с ног в+алит» у горожанки всё равно звучит «валИт»).
Запуск: python дубляж\\проба_ударения.py <голос> <ключ> <слово_как_в_тексте> <вариант> [<вариант> ...]
Вариант — запись слова для модели, например в+алит в+аалит валит. Каждый — с тремя seed.
Пишет голоса-клон\\сравнение\\ударение-<голос>\\NN <вариант> seed<S>.ogg и список.txt.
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

voice, key, word, variants = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
row = next(r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
           if r['голос'] == voice and r['ключ'] == key)
files, _ = A.read_pamt('0006')
e = next(f for f in files if f['path'].endswith('.wem')
         and f['path'].split('/')[-1][:-4].lower() == (voice + '_' + key).lower())
game = G.wem_seconds(e)
from ruaccent import RUAccent                                   # noqa: E402
from f5_tts.infer.utils_infer import preprocess_ref_audio_text  # noqa: E402
acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
quiet = lambda *a, **k: None    # noqa: E731
d = os.path.join(G.REFS, voice)
rf, rt = preprocess_ref_audio_text(os.path.join(d, 'ref.wav'),
                                   open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip(), show_info=quiet)
rlen = sf.info(rf).duration
tts = G.Model().load()
text = G.clean_ru(row['текст'])
stressed = G.fix_vse(text, acc.process_all(text))
plain = stressed.replace('+', '')
i = plain.lower().rfind(word.lower())
# позиция слова в тексте с ударениями: пропускаем «+» до нужной буквы
pos, k = 0, 0
while k < i:
    if stressed[pos] != '+':
        k += 1
    pos += 1
end, k = pos, 0
while k < len(word):
    if stressed[end] != '+':
        k += 1
    end += 1
out = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'ударение-' + voice)
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out)
lst, n = [], 0
for v in variants:
    st = stressed[:pos] + v + stressed[end:]
    for seed in (42, 7, 2024):
        n += 1
        with contextlib.redirect_stdout(io.StringIO()):
            wav, sr, _ = tts.infer(ref_file=rf, ref_text=rt, gen_text=st, seed=seed, show_info=quiet,
                                   progress=None, fix_duration=rlen + G.target_seconds(game, st))
        wav = G.trim(np.asarray(wav, dtype='float32'), sr)
        name = '%02d %s seed%d' % (n, v, seed)
        sf.write(os.path.join(out, name + '.ogg'), wav, sr, format='OGG', subtype='VORBIS')
        lst.append('%02d  %s' % (n, st))
        print(lst[-1], flush=True)
open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8-sig').write('\n'.join(lst))
