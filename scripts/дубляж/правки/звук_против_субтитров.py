"""Как часто английский звук расходится с английским субтитром (вопрос Anatoly 02.12.2026).
Распознаём оригинал Whisper'ом (en) и сравниваем со своим субтитром по буквам.
Запуск: python правки\звук_против_субтитров.py [N=600] — случайная выборка основной игры."""
import os, sys, re, csv, random, difflib, subprocess
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); os.chdir(HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
import numpy as np, soundfile as sf, torch
from scipy.signal import resample_poly
from сопоставить import load_lines
from образец_f5 import clean_en
import проверка as P
N = int(sys.argv[1]) if len(sys.argv) > 1 else 600
en = load_lines('0020')
ORIG = os.path.join(ROOT, 'оригинал-англ', 'игра')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
rows = [r for r in csv.DictReader(open('реплики.tsv', encoding='utf-8'), delimiter='\t')
        if r['голос'] and r['ключ'] in en and os.path.exists(os.path.join(ORIG, (r['голос'] + '_' + r['ключ']).lower() + '.wem'))]
random.seed(42)
rows = random.sample(rows, N)
proc_m = P.Asr()
def letters(t): return re.sub(r'[^a-z]', '', t.lower())
tmp = os.path.join(ROOT, 'дубляж-готово', '_en.wav')
res = []
for i in range(0, N, 16):
    part = rows[i:i + 16]; waves = []
    for r in part:
        subprocess.run([VGM, '-o', tmp, os.path.join(ORIG, (r['голос'] + '_' + r['ключ']).lower() + '.wem')], capture_output=True)
        a, sr = sf.read(tmp, dtype='float32'); a = a.mean(1) if a.ndim > 1 else a
        waves.append(resample_poly(a, 16000, sr).astype('float32') if sr != 16000 else a)
    feats = proc_m.proc(waves, sampling_rate=16000, return_tensors='pt').input_features
    with torch.inference_mode():
        ids = proc_m.model.generate(feats.to('cuda', torch.float16), language='en', task='transcribe', max_new_tokens=160)
    heard = proc_m.proc.batch_decode(ids, skip_special_tokens=True)
    for r, h in zip(part, heard):
        sub = clean_en(en[r['ключ']][1])
        a, b = letters(sub), letters(h)
        ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else (1.0 if a == b else 0.0)
        res.append((ratio, len(a), r['голос'], r['ключ'], sub, h.strip(), r['текст']))
os.remove(tmp)
long_ = [x for x in res if x[1] >= 15]
for lo in (0.9, 0.8, 0.6, 0.4):
    print('сходство < %.1f: %d из %d длинных (%.1f%%)' % (lo, sum(x[0] < lo for x in long_), len(long_), 100 * sum(x[0] < lo for x in long_) / len(long_)))
print()
for x in sorted(long_)[:25]:
    print('%.2f | субтитр: %s\n     | звук:    %s\n     | перевод: %s' % (x[0], x[4][:90], x[5][:90], x[6][:90]))
