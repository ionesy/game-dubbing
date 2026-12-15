"""Склейка из трёх частей (Anatoly 02.12.2026, «Применено 02.12», фраза 03): стон в начале — из оригинала,
слова — наши русские, стон в конце — из оригинала. nhm_adult_soldier_6 «А... умри! Умри! А-а-а-а!» / «Ugh... die! Die! Ahhh!»
Запуск: python правки\склейка_3ч.py <голос> <ключ> [пакет игра|dlc]"""
import os, sys, re, subprocess
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); os.chdir(HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
import numpy as np, soundfile as sf, torch
from math import gcd
from scipy.signal import resample_poly
from transformers import pipeline
RU = set('а о у э ы и е ах ох ух эх ой ай агх аргх гх кх кха кхе кхм хм мм м хе ха хи хо фух уф фу тьфу гр р н тц ц ык ик уй эгх ыг аг ург хр бр пф хех хах хых ых'.split())
EN = set('a ah aah oh ooh uh uhh ugh argh agh gah gh hm hmm mm mmm huh ha hah heh hehe haha ahh ow ouch grr gr ngh nngh hngh phew pff hrm hmph urgh ergh eh er erm um tch tsk oof whoa gasp'.split())
def norm(w): return re.sub(r'(.)\1+', r'\1', w.replace('-', ''))
def ru_ok(w): w = norm(w); return w in RU or bool(re.fullmatch(r'(х[аеиоы])+', w))
def en_ok(w): w = norm(w); return w in EN or bool(re.fullmatch(r'a+h*|o+h*|u+[gh]*|n+g*h*|g+h*|r+|m+', w))
v, k = sys.argv[1], sys.argv[2]
pack = sys.argv[3] if len(sys.argv) > 3 else 'игра'
BIN = r'D:\Claude\Корзина\дубляж-правки\стоны'
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3-turbo', torch_dtype=torch.float16, device='cuda')
def load(p):
    a, sr = sf.read(p, dtype='float32'); return (a.mean(1) if a.ndim > 1 else a), sr
def span(a, sr, lang, ok):
    """(начало первого, конец последнего) настоящего слова"""
    s = e = None
    for c in asr({'raw': a, 'sampling_rate': sr}, return_timestamps='word', generate_kwargs={'language': lang})['chunks']:
        ww = [x for x in re.findall(r"[a-zа-яё'\-]+", c['text'].lower()) if x.strip("-'")]
        print('   ', lang, c['timestamp'], c['text'])
        if ww and not all(ok(x) for x in ww):
            if s is None: s = c['timestamp'][0]
            e = c['timestamp'][1] if c['timestamp'][1] is not None else len(a) / sr
    return s, e
o = os.path.join(ROOT, 'дубляж-готово', '_o.wav')
subprocess.run([VGM, '-o', o, os.path.join(ROOT, 'оригинал-англ', pack, (v + '_' + k).lower() + '.wem')], capture_output=True)
ow, osr = load(o); os.remove(o)
rw, rsr = load(os.path.join(BIN, v + '__' + k + '.ogg'))      # наш прежний, целиком по-русски
es, ee = span(ow, osr, 'en', en_ok)
rs, re_ = span(rw, rsr, 'ru', ru_ok)
print('оригинал: слова %.2f–%.2f из %.2f; наш: слова %.2f–%.2f из %.2f' % (es, ee, len(ow) / osr, rs, re_, len(rw) / rsr))
def rs_(x):
    if osr == rsr: return x
    g = gcd(osr, rsr); return resample_poly(x, rsr // g, osr // g).astype('float32')
def fade(x, a=0.02, b=0.02):
    x = x.copy(); n, m = int(a * rsr), int(b * rsr)
    if n: x[:n] *= np.linspace(0, 1, n)
    if m: x[-m:] *= np.linspace(1, 0, m)
    return x
head = rs_(ow[:int((es + 0.02) * osr)])
mid = rw[int(max(0, rs - 0.04) * rsr):int((re_ + 0.06) * rsr)]
tail = rs_(ow[int(max(0, ee - 0.03) * osr):])
gap = np.zeros(int(0.06 * rsr), 'float32')
y = np.concatenate([fade(head, 0, 0.03), gap, fade(mid, 0.01, 0.01), gap, fade(tail, 0.03, 0)])
dst = os.path.join(ROOT, 'дубляж-готово', v, k + '.ogg')
sf.write(dst + '.part', y, rsr, format='OGG', subtype='VORBIS'); os.replace(dst + '.part', dst)
print('готово %.2f с (оригинал %.2f)' % (len(y) / rsr, len(ow) / osr))
