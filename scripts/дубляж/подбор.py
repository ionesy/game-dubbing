# -*- coding: utf-8 -*-
"""Подбор дубля реплики по тембру и концу фразы (25.11.2026).

Оценка Anatoly пробы «по реплике» (образец — английский оригинал этой же фразы):
интонация хорошая, но
  • голос задирается вверх — «писклявый», «металлический» (Дамиан 346 Гц при
    оригинале 195, ведьма 339/215, горожанка 440/315; у хороших — почти как оригинал);
    у Клиффа в крике «В атаку!» тембр выше его обычного голоса в 3,4 раза;
  • съеден последний звук: «шанс» — модели не хватило времени (запись кончилась
    на «с»), «рядах» — тихое «х» срезал trim с порогом 0,01.
Кодировщик голоса (Chatterbox VE) отличить плохие от хороших не смог (11 «отлично» —
0,72, 09 «писклявый» — 0,72), а высота тона — смогла. Поэтому:
  высоко = F0 > 200 Гц и (F0 > 1,25 × F0 оригинала или F0 > 2 × обычного F0 персонажа)
  конец  = в сырой записи последние 60 мс громче четверти обычной громкости речи
Высоко → пробуем другой seed, потом склейку (спокойная фраза + оригинал), берём
ближайший к норме. Конец → ещё попытка длиннее.

Поправки после второй пробы (27.11.2026):
  • первый дубль — ровно как в первой пробе (без запаса времени): запас 0,25 с всем
    подряд поменял интонацию хорошей 07 («было хорошо, просто концовка была нужна»).
    Запас — только отдельным дублем, если первый не прошёл (горожанка 14 «годится»
    вышла именно с ним);
  • склейка с криком дала «два голоса» (01) — ловим split(); оригинал-крик (F0 выше
    обычного в 1,6+ раза) склеиваем не со спокойной, а с громкой фразой персонажа;
  • последний запасной дубль — общий образец персонажа (как сейчас в игре): голос
    ровный, интонация проще, но без разнобоя.
"""
import numpy as np

HIGH_MIN = 200.0       # ниже — не трогаем (низкие мужские голоса трекер путает, Унгка)
HIGH_VS_ORIG = 1.25
HIGH_VS_SPK = 2.0


def _mono16(w, sr):
    from math import gcd
    from scipy.signal import resample_poly
    w = np.asarray(w, dtype='float32')
    if w.ndim > 1:
        w = w.mean(axis=1)
    if sr != 16000:
        g = gcd(sr, 16000)
        w = resample_poly(w, 16000 // g, sr // g).astype('float32')
    return w


def f0(w, sr):
    """Медиана высоты тона по озвученным кадрам, Гц (0 — не нашлось)."""
    import librosa
    w = _mono16(w, sr)
    if len(w) < 4000:
        return 0.0
    hop = 160
    f = librosa.yin(w, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=hop)
    e = librosa.feature.rms(y=w, frame_length=1024, hop_length=hop)[0][:len(f)]
    f = f[:len(e)]
    voiced = (e > 0.3 * np.median(e[e > 0.01])) if (e > 0.01).any() else e > 0
    f = f[voiced & (f > 61) & (f < 599)]
    return float(np.median(f)) if len(f) > 10 else 0.0


def split(w, sr):
    """«Два голоса»: начало и конец фразы разной высоты (склейка спокойной фразы с криком —
    Клифф «В атаку!» ~300 Гц, а дальше ~110 Гц, 27.11.2026). Отношение медиан первой и
    последней трети озвученных кадров."""
    import librosa
    w = _mono16(w, sr)
    if len(w) < 8000:
        return 1.0
    f = librosa.yin(w, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=160)
    e = librosa.feature.rms(y=w, frame_length=1024, hop_length=160)[0][:len(f)]
    f = f[:len(e)]
    if not (e > 0.01).any():
        return 1.0
    f = f[(e > 0.3 * np.median(e[e > 0.01])) & (f > 61) & (f < 599)]
    if len(f) < 30:
        return 1.0
    n = len(f) // 3
    a, b = np.median(f[:n]), np.median(f[-n:])
    return float(max(a, b) / min(a, b))


SPLIT_MAX = 1.6


def voice_stats(w, sr):
    """(HNR дБ, плоскость спектра) по озвученным кадрам. HNR — сколько в голосе тона
    против шума: у хриплого/сиплого ниже. Плоскость — у «металлического»/шумного выше."""
    import librosa
    w = _mono16(w, sr)
    if len(w) < 8000:
        return 0.0, 0.0
    n, hop = 640, 160
    f = librosa.yin(w, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=hop)
    e = librosa.feature.rms(y=w, frame_length=1024, hop_length=hop)[0][:len(f)]
    fl = librosa.feature.spectral_flatness(y=w, n_fft=1024, hop_length=hop)[0][:len(f)]
    f = f[:len(e)]
    if not (e > 0.01).any():
        return 0.0, 0.0
    voiced = (e > 0.3 * np.median(e[e > 0.01])) & (f > 61) & (f < 599)
    win = np.hanning(n)
    wa = np.fft.irfft(np.abs(np.fft.rfft(win, 2 * n)) ** 2)[:n]
    hs = []
    for i in np.where(voiced)[0]:
        a = i * hop - n // 2
        if a < 0 or a + n > len(w):
            continue
        x = (w[a:a + n] - w[a:a + n].mean()) * win
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, 2 * n)) ** 2)[:n]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0] / np.maximum(wa / wa[0], 1e-3)
        lag = 16000.0 / f[i]
        lo, hi = int(lag * 0.9), min(int(lag * 1.1) + 1, n // 2)
        if hi <= lo:
            continue
        r = float(np.clip(ac[lo:hi].max(), 1e-3, 0.999))
        hs.append(10 * np.log10(r / (1 - r)))
    h = float(np.median(hs)) if len(hs) > 10 else 0.0
    return h, float(np.median(fl[voiced])) if voiced.any() else 0.0


def f0_file(path):
    import soundfile as sf
    w, sr = sf.read(path, dtype='float32')
    return f0(w, sr)


def too_high(f, f_orig, f_spk):
    if f <= HIGH_MIN:
        return 0.0
    lim = min(HIGH_VS_ORIG * f_orig if f_orig else 1e9, HIGH_VS_SPK * f_spk if f_spk else 1e9)
    return max(0.0, f / lim - 1.0) if lim < 1e9 else 0.0


def ran_out(w, sr):
    """Запись кончилась на звуке: модели не хватило отведённого времени."""
    w = np.abs(np.asarray(w, dtype='float32'))
    n = int(0.03 * sr)
    if len(w) < n * 10:
        return False
    fr = np.sqrt(np.convolve(w ** 2, np.ones(n) / n, mode='valid')[::n])
    speech = fr[fr > 0.02]
    if not len(speech):
        return False
    return float(fr[-2:].mean()) > 0.25 * float(np.median(speech))


END_SILENCE = 0.045   # с тишины в конце сырой записи: меньше — модель не договорила


def no_room(w, sr, thr=0.006):
    """Модель не успела договорить: после речи почти нет тишины.
    Замер 27.11.2026 на 15 фразах: договорённые оставляют ≥0,05 с тишины, а съевшие
    конец (07 «рядах», 15 «шанс», 05, 08, 01) — 0,00 с. Тихое «х» прежняя проверка
    по громкости (ran_out) не ловила."""
    w = np.abs(np.asarray(w, dtype='float32'))
    idx = np.where(w > thr)[0]
    return bool(len(idx)) and (len(w) - idx[-1]) / sr < END_SILENCE


def extend_end(tts, ref_file, ref_text, gen_text, raw, sr, spec, seed, cut=0.35, add=0.4):
    """Дописать конец, не трогая остальное (режим правки F5, как speech_edit.py).
    Любая прибавка времени перекраивает фразу целиком (мелодия совпадает на 0,0–0,5,
    27.11.2026), поэтому держим готовый дубль, а заново рисуем только последние
    cut секунд речи и add секунд после. Вернёт (wav, spec) или None (длинная фраза
    шла несколькими кусками — тогда правку не делаем)."""
    import torch
    import torchaudio
    from f5_tts.model.utils import convert_char_to_pinyin
    m = tts.ema_model
    hop = m.mel_spec.hop_length
    tsr = m.mel_spec.target_sample_rate
    spec = np.asarray(spec)
    if spec.shape[1] * hop > len(raw) + 4 * hop or spec.shape[1] * hop < len(raw) - 4 * hop:
        return None                     # спектр не той длины — кусков было несколько
    audio, a_sr = torchaudio.load(ref_file)
    if audio.shape[0] > 1:
        audio = audio.mean(dim=0, keepdim=True)
    rms = torch.sqrt(torch.mean(torch.square(audio)))
    if rms < 0.1:
        audio = audio * 0.1 / rms
    if a_sr != tsr:
        audio = torchaudio.transforms.Resample(a_sr, tsr)(audio)
    dev = next(m.parameters()).device
    audio = audio.to(dev)
    ref_len = audio.shape[-1] // hop
    with torch.inference_mode():
        ref_mel = m.mel_spec(audio).permute(0, 2, 1)[:, :ref_len, :]
    idx = np.where(np.abs(raw) > 0.006)[0]
    end = (idx[-1] if len(idx) else len(raw)) * tsr // sr // hop
    keep = max(int(end - cut * tsr / hop), 1)
    new = int((cut + add) * tsr / hop)
    gen = torch.from_numpy(spec.T[:keep]).unsqueeze(0).to(dev, ref_mel.dtype)
    n_mel = ref_mel.shape[-1]
    cond = torch.cat([ref_mel, gen, torch.zeros(1, new, n_mel, device=dev, dtype=ref_mel.dtype)], dim=1)
    mask = torch.cat([torch.ones(1, ref_len + keep, dtype=torch.bool, device=dev),
                      torch.zeros(1, new, dtype=torch.bool, device=dev)], dim=1)
    rt = ref_text + ' ' if len(ref_text[-1].encode('utf-8')) == 1 else ref_text
    with torch.inference_mode():
        out, _ = m.sample(cond=cond, text=convert_char_to_pinyin([rt + gen_text]), duration=cond.shape[1],
                          steps=32, cfg_strength=2.0, sway_sampling_coef=-1, seed=seed, edit_mask=mask)
        out = out.to(torch.float32)[:, ref_len:, :].permute(0, 2, 1)
        wav = tts.vocoder.decode(out) if tts.mel_spec_type == 'vocos' else tts.vocoder(out)
        if rms < 0.1:
            wav = wav * rms / 0.1
    return wav.squeeze().cpu().numpy(), out[0].cpu().numpy()


def trim(w, sr, thr=0.01, pad_a=0.08, end_thr=0.003, pad_b=0.15):
    """Как генератор.trim, но конец режем по тихому порогу и с затуханием —
    глухие «х», «с», «ть» не срезаются."""
    w = np.asarray(w, dtype='float32')
    a_idx = np.where(np.abs(w) > thr)[0]
    if not len(a_idx):
        return w
    b_idx = np.where(np.abs(w) > end_thr)[0]
    a = max(a_idx[0] - int(pad_a * sr), 0)
    b = min(b_idx[-1] + int(pad_b * sr), len(w))
    out = w[a:b].copy()
    k = min(int(0.04 * sr), len(out))
    out[-k:] *= np.linspace(1, 0, k, dtype='float32')
    return out
