"""Отрезки звука по паузам (громкость ниже пика на 30 дБ дольше 0,08 с) — для ручных склеек.
Запуск: python правки\\отрезки.py <файл.ogg|wav|wem> [...]"""
import os, sys, subprocess, tempfile
import numpy as np
import soundfile as sf
import librosa
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')


def load(p):
    if p.lower().endswith('.wem'):
        t = os.path.join(tempfile.gettempdir(), '_otrezki.wav')
        subprocess.run([VGM, '-o', t, p], capture_output=True)
        a, sr = sf.read(t, dtype='float32')
        os.remove(t)
    else:
        a, sr = sf.read(p, dtype='float32')
    return (a.mean(1) if a.ndim > 1 else a), sr


def segments(a, sr, below=30, gap=0.08, hop=240):
    e = librosa.feature.rms(y=a, frame_length=1024, hop_length=hop)[0]
    db = 20 * np.log10(e + 1e-6)
    on = db > db.max() - below
    segs, s = [], None
    for i, x in enumerate(list(on) + [False]):
        t = i * hop / sr
        if x and s is None:
            s = t
        if not x and s is not None:
            if segs and s - segs[-1][1] < gap:
                segs[-1] = (segs[-1][0], t)
            else:
                segs.append((s, t))
            s = None
    return [(round(a_, 2), round(min(b, len(a) / sr), 2)) for a_, b in segs if b - a_ > 0.05]


if __name__ == '__main__':
    for p in sys.argv[1:]:
        a, sr = load(p)
        print('%.2f с  %s\n   %s' % (len(a) / sr, os.path.basename(p), segments(a, sr)))
