"""Варианты одной реплики «поживее» для прослушивания (развитие ярче.py, Anatoly 02.12.2026).
Образец — оригинал самой фразы (или его часть до --слова-до); дубли seed × cfg_strength 2/3;
отбор: без ошибок распознавания, «живость» (разброс тона и громкости) ближе к оригиналу.
--хвост-с <с> — после русских слов приклеить оригинал начиная с этой секунды (крик/стон).
Пишет 3 лучших и оригинал в <папка>. В дубляж не пишет.
Запуск: python правки\\варианты.py <голос> <ключ> <игра|dlc> "<русский текст>" "<подпись>" <папка>
                                     [--слова-до 3.3] [--хвост-с 3.5] [--n 3]"""
import os, sys, contextlib, io, subprocess
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
import numpy as np
import soundfile as sf
import librosa
from math import gcd
from scipy.signal import resample_poly
import генератор as G
import проверка as P
from образец_f5 import clean_en
from сопоставить import load_lines
from f5_tts.infer.utils_infer import preprocess_ref_audio_text

a = sys.argv[1:]
v, k, pack, words, label, out = a[:6]
opt = dict(zip(a[6::2], a[7::2]))
words_to = float(opt['--слова-до']) if '--слова-до' in opt else None
tail_from = float(opt['--хвост-с']) if '--хвост-с' in opt else None
N = int(opt.get('--n', 3))
os.makedirs(out, exist_ok=True)
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
o = os.path.join(out, '%s — оригинал.wav' % label)
subprocess.run([VGM, '-o', o, os.path.join(ROOT, 'оригинал-англ', pack, (v + '_' + k).lower() + '.wem')], capture_output=True)
ow, osr = sf.read(o, dtype='float32')
ow = ow.mean(1) if ow.ndim > 1 else ow
en = load_lines('0020')
if pack == 'dlc':
    en = dict(en, **load_lines('dlc/dlc_01/0020'))
words_sec = words_to or (tail_from if tail_from else len(ow) / osr)


def lively(w, sr):
    y = librosa.resample(w, orig_sr=sr, target_sr=16000) if sr != 16000 else w
    f = librosa.yin(y, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=160)
    e = librosa.feature.rms(y=y, frame_length=1024, hop_length=160)[0][:len(f)]
    f = f[:len(e)]
    if not (e > 0.01).any():
        return 0.0, 0.0
    vv = (e > 0.3 * np.median(e[e > 0.01])) & (f > 61) & (f < 599)
    if vv.sum() < 10:
        return 0.0, 0.0
    st, db = 12 * np.log2(f[vv]), 20 * np.log10(e[vv] + 1e-6)
    return float(np.percentile(st, 90) - np.percentile(st, 10)), float(np.percentile(db, 90) - np.percentile(db, 10))


o_live = lively(ow[:int(words_sec * osr)], osr)
from ruaccent import RUAccent
acc = RUAccent()
acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
G.fix_onnx_inputs(acc)
text = G.clean_ru(words)
stressed = G.fix_vse(text, acc.process_all(text))
asr = P.Asr()
tts = G.Model().load()
ref_file, ref_text = preprocess_ref_audio_text(o, clean_en(en[k][1]) if k in en else '', show_info=lambda *x, **y: None)
rlen = sf.info(ref_file).duration
got = []
for cfg in (2.0, 3.0):
    for seed in (42, 7, 123, 2024, 777):
        with contextlib.redirect_stdout(io.StringIO()):
            wav, sr, _ = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=stressed, seed=seed, cfg_strength=cfg,
                                   fix_duration=rlen + G.target_seconds(words_sec, stressed),
                                   show_info=lambda *x, **y: None, progress=None)
        wav = G.trim(np.asarray(wav, dtype='float32'), sr)
        g = gcd(sr, 16000)
        heard = asr([resample_poly(wav, 16000 // g, sr // g).astype('float32')])[0]
        bad = P.judge(text, heard)
        lv = lively(wav, sr)
        dist = abs(lv[0] - o_live[0]) / max(o_live[0], 1) + abs(lv[1] - o_live[1]) / max(o_live[1], 1)
        got.append((bool(bad), dist, cfg, seed, wav, sr, lv, heard.strip()))
got.sort(key=lambda x: (x[0], x[1]))
print('%s: оригинал тон %.1f пт, громкость %.1f дБ' % (label, *o_live))
for bad, dist, cfg, seed, wav, sr, lv, heard in got:
    print('   cfg %.0f seed %-4d тон %4.1f громк %4.1f  расст %.2f %s| %s' % (cfg, seed, lv[0], lv[1], dist, 'ПЛОХО ' if bad else '', heard[:50]))
for letter, (bad, dist, cfg, seed, wav, sr, lv, heard) in zip('АБВГД', got[:N]):
    y = wav
    if tail_from is not None:
        t = ow[int(tail_from * osr):]
        if osr != sr:
            g = gcd(osr, sr)
            t = resample_poly(t, sr // g, osr // g).astype('float32')
        t = t.copy()
        n = int(0.02 * sr)
        t[:n] *= np.linspace(0, 1, n)
        y = np.concatenate([wav, np.zeros(int(0.15 * sr), 'float32'), t])
    sf.write(os.path.join(out, '%s — вариант %s (cfg %.0f, seed %d).ogg' % (label, letter, cfg, seed)), y, sr,
             format='OGG', subtype='VORBIS')
