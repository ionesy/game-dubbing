"""Применить одобренное Anatoly 02.12.2026 («применяй всё»):
A. Только крик/стон в обоих языках — оставить звук оригинала: «-» в текст-правки.tsv, наш .ogg убрать.
B. Слова + нечленораздельный стон в конце — наши русские слова + стон из оригинала (склейка).
C. Один английский клип на много реплик (солдаты «Help me!», md5 f3d3…) — во все «02 новый» из пробы.
D. Выбранные варианты: 03 Ян — В, 04 ntm_adult_2 — А (целиком по-русски).
Заменённое — в Корзина\\дубляж-правки\\стоны\\, список ручных замен — дубляж\\ручные-замены.tsv.
Без --сделать только считает и показывает примеры."""
import os, sys, re, csv, shutil, hashlib, subprocess
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
import numpy as np
import soundfile as sf
from сопоставить import load_lines
from образец_f5 import clean_en

DONE = os.path.join(ROOT, 'дубляж-готово')
ORIG = os.path.join(ROOT, 'оригинал-англ')
BIN = r'D:\Claude\Корзина\дубляж-правки\стоны'
PROBA = os.path.join(ROOT, 'Примеры', 'Проба 02.12 — крики и стоны')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
TMP = os.path.join(DONE, '_tmp_стоны')
os.makedirs(BIN, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
SKIP_VOICES = {'unique_antumbraarchon'}
RU = set('а о у э ы и е ах ох ух эх ой ай агх аргх гх кх кха кхе кхм хм мм м хе ха хи хо фух уф фу тьфу '
         'гр р н тц ц ык ик уй эгх ыг аг ург хр бр пф хех хах хых ых'.split())
EN = set('a ah aah oh ooh uh uhh ugh argh agh gah gh hm hmm mm mmm huh ha hah heh hehe haha ahh ow ouch grr gr '
         'ngh nngh hngh phew pff hrm hmph urgh ergh eh er erm um tch tsk oof whoa gasp'.split())
MO_RU = set('а ах ух агх аргх гх кх ых'.split())                     # нечленораздельный стон в конце
MO_EN = set('ah argh agh ugh ngh gah uh gh nngh hngh urgh'.split())   # «oh/ow» словоподобные — не клеим (04)


def norm(w):
    return re.sub(r'(.)\1+', r'\1', w.replace('-', ''))


def ru_ok(w):
    w = norm(w)
    return w in RU or bool(re.fullmatch(r'(х[аеиоы])+', w))


def en_ok(w):
    w = norm(w)
    return (w in EN or bool(re.fullmatch(r'(h[aeiou])+', w))
            or bool(re.fullmatch(r'a+h*|o+h*|u+[gh]*|n+g*h*|g+h*|r+|m+', w)))


def ru_words(t):
    t = re.sub(r'\{[^{}]*#([^{}]*)\}', r'\1', t)
    return [w for w in re.findall(r'[а-яё\-]+', t.lower()) if w.strip('-')]


def en_words(t):
    t = re.sub(r'\*[^*]*\*|\([^)]*\)|\[[^\]]*\]', ' ', t)
    return [w for w in re.findall(r"[a-z\-']+", t.lower()) if w.strip("-'")]


def stage(t):
    return bool(re.fullmatch(r'\s*[\(\*\[].*[\)\*\]]\s*', t))


manual = []


def keep(v, k, why):
    p = os.path.join(DONE, v, k + '.ogg')
    if os.path.exists(p):
        shutil.copy2(p, os.path.join(BIN, v + '__' + k + '.ogg'))
    manual.append((k, v, why))


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


fix_f = os.path.join(HERE, 'текст-правки.tsv')
fixed = {(r['ключ'], r['голос']) for r in csv.DictReader(open(fix_f, encoding='utf-8'), delimiter='\t')}
en_main = load_lines('0020')
packs = {'игра': ('реплики.tsv', en_main), 'dlc': ('реплики-dlc.tsv', dict(en_main, **load_lines('dlc/dlc_01/0020')))}

# C: группа одного клипа
GROUP = 'f3d3a2692ad0bd46e4ae5c80af05c932'
size = os.path.getsize(os.path.join(ORIG, 'игра', 'nhm_adult_soldier_4_aidialogstringinfo_criminal_03152.wem'))
best02 = os.path.join(PROBA, [f for f in os.listdir(PROBA) if f.startswith('02 ') and f.endswith('новый.ogg')][0])
group = set()
for pack in ('игра', 'dlc'):
    d = os.path.join(ORIG, pack)
    for f in os.listdir(d):
        p = os.path.join(d, f)
        if f.endswith('.wem') and os.path.getsize(p) == size and md5(p) == GROUP:
            group.add(f[:-4].lower())
# D: выбранные варианты
CHOSEN = {('unique_yann', 'imp_banquet_2400_npc_00_00010'):
          os.path.join(PROBA, 'ярче', '03 Ян — вариант В (cfg 3, seed 42).ogg'),
          ('ntm_adult_2', 'aidialogstringinfogroup_bump_07495'):
          os.path.join(PROBA, 'ярче', '04 ntm_adult_2 целиком по-русски — вариант А (cfg 2, seed 123).ogg')}

pure, tails, grp = [], [], []
for pack, (lines, en) in packs.items():
    for r in csv.DictReader(open(lines, encoding='utf-8'), delimiter='\t'):
        v, k = r['голос'], r['ключ']
        if not v or v in SKIP_VOICES or (k, v) in fixed or (v, k) in CHOSEN:
            continue
        if not os.path.exists(os.path.join(DONE, v, k + '.ogg')):
            continue
        if (v + '_' + k).lower() in group:
            grp.append((v, k))
            continue
        if k not in en:
            continue
        et, rt = clean_en(en[k][1]), r['текст']
        rw, ew = ru_words(rt), en_words(et)
        if (stage(rt) or (rw and all(map(ru_ok, rw)))) and (stage(et) or all(map(en_ok, ew))):
            pure.append((pack, v, k, rt, et))
            continue
        if (rw and ew and not rt.rstrip().endswith('?') and norm(rw[-1]) in MO_RU and norm(ew[-1]) in MO_EN
                and not all(map(ru_ok, rw)) and not all(map(en_ok, ew))):
            wem = os.path.join(ORIG, pack, (v + '_' + k).lower() + '.wem')
            if os.path.exists(wem):
                tails.append((pack, v, k, rt, et, wem))

print('A только крик/стон: %d (игра %d, DLC %d)' % (len(pure), sum(p[0] == 'игра' for p in pure),
                                                    sum(p[0] == 'dlc' for p in pure)))
print('B слова+стон: %d' % len(tails))
print('C общий клип: %d' % len(grp))
if '--сделать' not in sys.argv:
    import random
    random.seed(3)
    for x in random.sample(pure, 15):
        print('  A', x[1:])
    for x in tails:
        print('  B', x[1:5])
    sys.exit()

# A
with open(fix_f, 'a', encoding='utf-8', newline='') as w:
    for pack, v, k, rt, et in pure:
        keep(v, k, 'крик/стон — звук оригинала')
        os.remove(os.path.join(DONE, v, k + '.ogg'))
        w.write('%s\t%s\t-\tAnatoly 02.12.2026: только крик/стон («%s» / «%s») — звук оригинала\n' % (k, v, rt, et))
# C, D
for v, k in grp:
    keep(v, k, 'общий клип солдат — «02 новый» из пробы')
    shutil.copy2(best02, os.path.join(DONE, v, k + '.ogg'))
for (v, k), src in CHOSEN.items():
    keep(v, k, 'выбор Anatoly: ' + os.path.basename(src))
    shutil.copy2(src, os.path.join(DONE, v, k + '.ogg'))

# B
import torch
from transformers import pipeline
from scipy.signal import resample_poly
from math import gcd
asr = pipeline('automatic-speech-recognition', model='openai/whisper-large-v3-turbo',
               torch_dtype=torch.float16, device='cuda')


def load(p):
    a, sr = sf.read(p, dtype='float32')
    return (a.mean(1) if a.ndim > 1 else a), sr


def last_real(a, sr, lang, ok):
    t = None
    out = asr({'raw': a, 'sampling_rate': sr}, return_timestamps='word', generate_kwargs={'language': lang})
    for c in out['chunks']:
        ww = [x for x in re.findall(r"[a-zа-яё'\-]+", c['text'].lower()) if x.strip("-'")]
        if ww and not all(ok(x) for x in ww):
            t = c['timestamp'][1] if c['timestamp'][1] is not None else len(a) / sr
    return t


nb = 0
for pack, v, k, rt, et, wem in tails:
    o = os.path.join(TMP, 'o.wav')
    subprocess.run([VGM, '-o', o, wem], capture_output=True)
    ow, osr = load(o)
    rp = os.path.join(DONE, v, k + '.ogg')
    rw_, rsr = load(rp)
    ru_end, en_end = last_real(rw_, rsr, 'ru', ru_ok), last_real(ow, osr, 'en', en_ok)
    if ru_end is None or en_end is None or en_end >= len(ow) / osr - 0.15:
        print('  пропуск', v, k, ru_end, en_end)
        continue
    tail = ow[int(max(0, en_end - 0.03) * osr):]
    if osr != rsr:
        g = gcd(osr, rsr)
        tail = resample_poly(tail, rsr // g, osr // g).astype('float32')
    tail = tail.copy()
    n = int(0.03 * rsr)
    tail[:n] *= np.linspace(0, 1, n)
    part = rw_[:int((ru_end + 0.06) * rsr)].copy()
    m = int(0.01 * rsr)
    part[-m:] *= np.linspace(1, 0, m)
    keep(v, k, 'слова + стон оригинала')
    sf.write(rp + '.part', np.concatenate([part, np.zeros(int(0.08 * rsr), 'float32'), tail]), rsr,
             format='OGG', subtype='VORBIS')
    os.replace(rp + '.part', rp)
    nb += 1

mf = os.path.join(HERE, 'ручные-замены.tsv')
new = not os.path.exists(mf)
with open(mf, 'a', encoding='utf-8', newline='') as w:
    if new:
        w.write('ключ\tголос\tчто сделано\n')
    for k, v, why in manual:
        w.write('%s\t%s\t%s\n' % (k, v, why))
shutil.rmtree(TMP, ignore_errors=True)
print('готово: A %d, B %d, C %d, D %d' % (len(pure), nb, len(grp), len(CHOSEN)))
