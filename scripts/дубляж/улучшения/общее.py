"""Общее для ночных улучшений (03.12.2026): пути, оригиналы, «живость», генерация дублей с отбором.
Скрипты шагов лежат рядом; каждый печатает «ХОД n/m <что>» — общая задача переводит это в шкалу."""
import contextlib
import csv
import io
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DUB = os.path.dirname(HERE)                     # ...\дубляж
ROOT = os.path.dirname(DUB)                     # ...\Crimson Desert
sys.path.insert(0, DUB)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
os.environ.setdefault('HF_HUB_OFFLINE', '1')
import numpy as np                              # noqa: E402
import soundfile as sf                          # noqa: E402

DONE = os.path.join(ROOT, 'дубляж-готово')
ORIG = os.path.join(ROOT, 'оригинал-англ')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
OUT_ROOT = os.path.join(ROOT, 'Примеры')
BIN = r'D:\Claude\Корзина\дубляж-улучшения'
STOP = os.path.join(DONE, 'СТОП-улучшения')
LOAD = float(os.environ.get('DUB_LOAD', '0.7'))
MANUAL = os.path.join(DUB, 'ручные-замены.tsv')


def say(*a):
    print(*a, flush=True)


def progress(n, m, what=''):
    say('ХОД %d/%d %s' % (n, m, what))


def stop_requested():
    return os.path.exists(STOP)


def rows_all():
    """[(пакет, строка реплики)] для игры и DLC."""
    out = []
    for pack, f in (('игра', 'реплики.tsv'), ('dlc', 'реплики-dlc.tsv')):
        for r in csv.DictReader(open(os.path.join(DUB, f), encoding='utf-8'), delimiter='\t'):
            if r['голос']:
                out.append((pack, r))
    return out


def manual_set():
    if not os.path.exists(MANUAL):
        return set()
    return {(r['голос'], r['ключ']) for r in csv.DictReader(open(MANUAL, encoding='utf-8'), delimiter='\t')}


def ogg_path(v, k):
    return os.path.join(DONE, v, k + '.ogg')


def wem_path(pack, v, k):
    return os.path.join(ORIG, pack, (v + '_' + k).lower() + '.wem')


def decode(wem, dst):
    subprocess.run([VGM, '-o', dst, wem], capture_output=True)
    return dst


def load(p):
    a, sr = sf.read(p, dtype='float32')
    return (a.mean(1) if a.ndim > 1 else a), sr


def lively(w, sr):
    """(разброс высоты тона, полутона; разброс громкости, дБ) по озвученным кадрам — 90–10 перцентиль."""
    import librosa
    y = librosa.resample(w, orig_sr=sr, target_sr=16000) if sr != 16000 else w
    if len(y) < 4000:
        return 0.0, 0.0
    f = librosa.yin(y, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=160)
    e = librosa.feature.rms(y=y, frame_length=1024, hop_length=160)[0][:len(f)]
    f = f[:len(e)]
    if not (e > 0.01).any():
        return 0.0, 0.0
    v = (e > 0.3 * np.median(e[e > 0.01])) & (f > 61) & (f < 599)
    if v.sum() < 10:
        return 0.0, 0.0
    st, db = 12 * np.log2(f[v]), 20 * np.log10(e[v] + 1e-6)
    return float(np.percentile(st, 90) - np.percentile(st, 10)), float(np.percentile(db, 90) - np.percentile(db, 10))


def live_dist(a, b):
    return abs(a[0] - b[0]) / max(b[0], 1) + abs(a[1] - b[1]) / max(b[1], 1)


def safe(t, n=40):
    t = re.sub(r'\{[^{}]*#([^{}]*)\}', r'\1', t)
    t = re.sub(r'\{[^{}]*\}|<[^>]+>', '', t)
    return re.sub(r'[\\/:*?"<>|]', '', t)[:n].rstrip(' .…')


def wait_game(G):
    while G.game_running():
        say('ПАУЗА запущена игра')
        time.sleep(30)


class Gen:
    """F5 + RUAccent + Whisper: дубли по образцу-оригиналу с отбором."""

    def __init__(self):
        import генератор as G
        import проверка as P
        from ruaccent import RUAccent
        self.G, self.P = G, P
        acc = RUAccent()
        acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
        G.fix_onnx_inputs(acc)
        self.acc = acc
        self.fem = G.female_voices()
        self.asr = P.Asr()
        self.tts = G.Model().load()
        self.tb = None

    def text(self, r):
        return self.G.ru_text(r, self.fem)

    def stressed(self, text, en=''):
        return self.G.fix_vse(text, self.acc.process_all(text), en)

    def throttle(self):
        if self.tb is not None and LOAD < 1:
            time.sleep((time.time() - self.tb) * (1 / LOAD - 1))
        self.tb = time.time()

    def heard_ok(self, text, wav, sr):
        """'' — чисто, иначе беда (текст/конец/начало/обрыв/тишина)."""
        from math import gcd
        from scipy.signal import resample_poly
        if not len(wav) or float(np.abs(wav).max()) < 0.03:
            return 'тишина'
        g = gcd(sr, 16000)
        w16 = resample_poly(wav, 16000 // g, sr // g).astype('float32')
        bad = self.P.verdict(text, self.asr([w16])[0], self.P.tail_peak(wav, sr))
        if not bad:
            import проверка_англ as E
            import язык_начала as LN
            h1 = E.first_half_text(self.asr, [w16])[0]
            if E.is_english(h1) and LN.translit_sim(h1, text) < 0.7:
                bad = 'начало'
        return bad

    def takes(self, ref_wav, ref_text, text, seconds, combos):
        """[(wav, sr, cfg, seed)] — дубли по образцу ref_wav длиной ~seconds."""
        from f5_tts.infer.utils_infer import preprocess_ref_audio_text
        from f5_tts.infer import utils_infer as U
        quiet = lambda *a, **k: None    # noqa: E731
        st = self.stressed(text)
        before = set(U._ref_audio_cache)
        rf, rt = preprocess_ref_audio_text(ref_wav, ref_text, show_info=quiet)
        rlen = sf.info(rf).duration
        out = []
        for cfg, seed in combos:
            self.throttle()
            with contextlib.redirect_stdout(io.StringIO()):
                wav, sr, _ = self.tts.infer(ref_file=rf, ref_text=rt, gen_text=st, seed=seed, cfg_strength=cfg,
                                            fix_duration=rlen + seconds, show_info=quiet, progress=None)
            out.append((self.G.trim(np.asarray(wav, dtype='float32'), sr), sr, cfg, seed))
        # F5 кладёт образцы в %TEMP%\tmp*.wav и не удаляет (28 ГБ за 5 дней, 30.11.2026)
        self.G._TEMP_REFS.update(v for kk, v in U._ref_audio_cache.items() if kk not in before)
        self.G.drop_temp_refs()
        return out


def backup(v, k, tag):
    os.makedirs(os.path.join(BIN, tag), exist_ok=True)
    p = ogg_path(v, k)
    if os.path.exists(p):
        import shutil
        shutil.copy2(p, os.path.join(BIN, tag, v + '__' + k + '.ogg'))


def write_ogg(v, k, wav, sr):
    p = ogg_path(v, k)
    sf.write(p + '.part', wav, sr, format='OGG', subtype='VORBIS')
    os.replace(p + '.part', p)


def note_manual(k, v, why):
    new = not os.path.exists(MANUAL)
    with open(MANUAL, 'a', encoding='utf-8', newline='') as w:
        if new:
            w.write('ключ\tголос\tчто сделано\n')
        w.write('%s\t%s\t%s\n' % (k, v, why))
