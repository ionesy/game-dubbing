"""Зловещая реверберация для голосов, у которых она есть в оригинале (Antumbra Archon —
просьба Anatoly 02.12.2026: «нет эха как в оригинале»).

Замер оригиналов Antumbra: ровный хвост ~0,75–1,2 с (−45 дБ), без отдельных повторов —
это зал, не эхо. Делаем свёрткой с синтетическим залом (затухающий шум).

Сухие файлы хранятся в дубляж\\эхо-сухие\\<голос>\\ — повторный запуск берёт их, а не уже
обработанные. Если генератор переозвучил реплику (файл в дубляж-готово не совпадает с
нашим прошлым результатом), новый файл считается сухим.
Хвост не длиннее английского оригинала: в игре файл должен влезть в слот оригинала.

Запуск: python эхо.py [голос …]   (без аргументов — все из EFFECTS)
Проба:  python эхо.py --проба <голос> <папка>  — сухой и обработанный рядом, в игру не пишет.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DONE = os.path.join(ROOT, 'дубляж-готово')
DRY = os.path.join(HERE, 'эхо-сухие')
ORIG = os.path.join(ROOT, 'оригинал-англ', 'игра')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')

# голос → (время хвоста RT60, с; доля «зала» в миксе; задержка первого отражения, с)
EFFECTS = {
    'unique_antumbraarchon': (2.4, 0.5, 0.025),
    # голос Атора для Посоха, Харзека и одной реплики босса (Anatoly 12.12.2026: «голос Атора подходит, переделай всех»)
    'unique_antumbrastaff': (2.4, 0.5, 0.025),
    'unique_antumbrakharzek': (2.4, 0.5, 0.025),
    'unique_bloodwalkercrussis': (2.4, 0.5, 0.025),
}
# голос → только эти реплики (остальные реплики голоса без эха)
ONLY_KEYS = {'unique_bloodwalkercrussis': {'blood_golem_9000_new_boss_00_00008'}}


def impulse(sr, rt60, pre, seed=1):
    rng = np.random.default_rng(seed)
    n = int(sr * rt60)
    t = np.arange(n) / sr
    ir = rng.standard_normal(n) * np.exp(-6.91 * t / rt60)      # −60 дБ к rt60
    # тёмный зал: верх гасим простым сглаживанием
    k = max(1, int(sr * 0.0006))
    ir = np.convolve(ir, np.ones(k) / k, mode='same')
    ir = np.concatenate([np.zeros(int(sr * pre)), ir])
    return ir / np.sqrt((ir ** 2).sum())


def orig_seconds(voice, key):
    wem = os.path.join(ORIG, voice + '_' + key + '.wem')
    if not os.path.exists(wem):     # реплики DLC (Харзек) — в оригинал-англ\\dlc
        wem = os.path.join(os.path.dirname(ORIG), 'dlc', voice + '_' + key + '.wem')
    if not os.path.exists(wem):
        return None
    out = subprocess.run([VGM, '-m', wem], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    import re
    sr = re.search(r'sample rate:\s*(\d+)', out)
    n = re.search(r'stream total samples:\s*(\d+)', out)
    return int(n.group(1)) / int(sr.group(1)) if sr and n else None


def process(dry_path, dst, rt60, wet, pre, limit):
    w, sr = sf.read(dry_path, dtype='float32')
    if w.ndim > 1:
        w = w.mean(axis=1)
    tail = 1.0
    x = np.concatenate([w, np.zeros(int(sr * tail), dtype='float32')])
    ir = impulse(sr, rt60, pre)
    n = len(x) + len(ir) - 1
    nf = 1 << (n - 1).bit_length()
    rev = np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
    rev *= np.sqrt((w ** 2).mean() / max((rev[:len(w)] ** 2).mean(), 1e-12))   # зал той же громкости
    y = (1 - wet) * x + wet * rev
    # длина: не короче сухого, хвост — не длиннее английского оригинала
    keep = len(w) + int(sr * tail)
    if limit:
        keep = min(keep, max(len(w), int(sr * limit)))
    y = y[:keep]
    fade = min(int(sr * 0.25), keep - len(w))
    if fade > 0:
        y[-fade:] *= np.linspace(1, 0, fade)
    peak = np.abs(y).max()
    if peak > 0.97:
        y *= 0.97 / peak
    sf.write(dst + '.part', y, sr, format='OGG', subtype='VORBIS')
    os.replace(dst + '.part', dst)


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def run_voice(voice):
    rt60, wet, pre = EFFECTS[voice]
    src_dir = os.path.join(DONE, voice)
    dry_dir = os.path.join(DRY, voice)
    os.makedirs(dry_dir, exist_ok=True)
    state_f = os.path.join(dry_dir, 'обработано.json')
    state = json.load(open(state_f, encoding='utf-8')) if os.path.exists(state_f) else {}
    n = 0
    for f in sorted(os.listdir(src_dir)):
        if not f.endswith('.ogg'):
            continue
        key = f[:-4]
        if voice in ONLY_KEYS and key not in ONLY_KEYS[voice]:
            continue
        cur = os.path.join(src_dir, f)
        dry = os.path.join(dry_dir, f)
        if state.get(key) != md5(cur):          # новый сухой файл от генератора (или первый запуск)
            shutil.copy2(cur, dry)
        process(dry, cur, rt60, wet, pre, orig_seconds(voice, key))
        state[key] = md5(cur)
        n += 1
    json.dump(state, open(state_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%s: эхо на %d реплик' % (voice, n))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == '--проба':
        voice, out = a[1], a[2]
        rt60, wet, pre = EFFECTS[voice]
        os.makedirs(out, exist_ok=True)
        for f in sorted(os.listdir(os.path.join(DONE, voice))):
            if f.endswith('.ogg'):
                process(os.path.join(DONE, voice, f), os.path.join(out, f), rt60, wet, pre,
                        orig_seconds(voice, f[:-4]))
        print('проба в', out)
    else:
        for v in (a or list(EFFECTS)):
            run_voice(v)
