r"""Мелодия фразы (линия тона) и её похожесть на оригинал (03.12.2026).
Проба «Вопросы»: из нескольких дублей Anatoly выбрал тот, чья мелодия ближе к английскому оригиналу
(вопрос слышен по подъёму на главном слове, не обязательно в конце фразы)."""
import numpy as np


def contour(w, sr, points=40):
    """Линия тона в полутонах от середины, растянутая на points точек (только звонкие участки). None — мало звука."""
    import librosa
    from math import gcd
    from scipy.signal import resample_poly
    w = np.asarray(w, dtype='float32')
    if w.ndim > 1:
        w = w.mean(1)
    g = gcd(sr, 16000)
    x = resample_poly(w, 16000 // g, sr // g).astype('float32')
    if len(x) < 4000:
        return None
    f, vf, _ = librosa.pyin(x, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=160)
    f = f[vf & ~np.isnan(f)]
    if len(f) < 10:
        return None
    st = 12 * np.log2(f / np.median(f))
    return np.interp(np.linspace(0, len(st) - 1, points), np.arange(len(st)), st)


def contour_file(path):
    import soundfile as sf
    w, sr = sf.read(path, dtype='float32')
    return contour(w, sr)


def similarity(a, b):
    """Корреляция двух линий тона: 1 — мелодия как у оригинала, 0 — не похожа, −1 — наоборот."""
    if a is None or b is None or np.std(a) < 1e-6 or np.std(b) < 1e-6:
        return -1.0
    return float(np.corrcoef(a, b)[0, 1])
