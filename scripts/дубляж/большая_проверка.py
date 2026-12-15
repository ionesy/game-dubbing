# -*- coding: utf-8 -*-
"""Большая проверка всего готового дубляжа (12.12.2026, Anatoly: «максимум того, на что способны»).

Шаги (каждый продолжает с места, повторный запуск пропускает сделанное):
  список   — все реплики игры и DLC, у которых есть наш .ogg: голос, ключ, текст для озвучки, английский оригинал
  звук     — процессор (пул процессов): длина, темп (букв/с), громкость против оригинала, перегруз, тишина
             внутри и в начале, обрыв в конце, высота тона (F0) против оригинала, похожесть мелодии,
             DNSMOS (естественность)
  gpu      — видеокарта: Whisper по-русски (сверка с текстом), вероятность английского языка,
             тембр (WavLM x-vector): похожесть дубля на свой оригинал
  отчёт    — подозрительные по каждому признаку (сравнение внутри голоса) → отчёт.tsv + прослушка
Пишет в дубляж-готово\\большая-проверка\\. В игру и в дубляж-готово\\<голос>\\ ничего не пишет.
Ход — строки «ШКАЛА процент|что|осталось» (jobs\\bolshaya-*.ps1). DUB_LOAD — доля работы видеокарты.
"""
import csv
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
DONE = os.path.join(ROOT, 'дубляж-готово')
OUT = os.path.join(DONE, 'большая-проверка')
LIST = os.path.join(OUT, 'список.tsv')
SOUND = os.path.join(OUT, 'звук.tsv')
GPU = os.path.join(OUT, 'gpu.tsv')
ORIG = os.path.join(ROOT, 'оригинал-англ')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
TMP = os.path.join(r'D:\Claude\Корзина', 'большая-проверка')
STOP = os.path.join(DONE, 'СТОП-большая')     # и СТОП-bolshaya-* от кнопки «Стоп» на шкале
LOAD = float(os.environ.get('DUB_LOAD', '0.8'))


def bar(i, n, what, t0, done0=0):
    el = time.time() - t0
    k = i - done0
    eta = ''
    if k > 0:
        m = el / k * (n - i) / 60
        eta = '~%d мин' % max(1, round(m)) if m < 90 else '~%.1f ч' % (m / 60)
    print('ШКАЛА %.1f|%s|%s' % (100.0 * i / max(n, 1), what, eta), flush=True)


def stopped():
    return os.path.exists(STOP) or any(n.startswith('СТОП-bolshaya') for n in os.listdir(DONE))


_gchk = [0.0]
GAME_EXE = ('crimsondesert.exe', 'cs2.exe')     # как в генераторе


def wait_game():
    """Пока запущена игра — пауза (правило проекта), проверка раз в 30 с."""
    if time.time() - _gchk[0] < 30:
        return
    import psutil
    while not stopped() and any((p.info['name'] or '').lower() in GAME_EXE for p in psutil.process_iter(['name'])):
        print('пауза: запущена игра', flush=True)
        time.sleep(30)
    _gchk[0] = time.time()


def read_tsv(p):
    if not os.path.exists(p):
        return []
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))


def done_tags(p):
    """Сделанные без ошибки (упавшие — например, нехватка памяти — повторяются; в отчёте берётся последняя строка)."""
    return {r['голос'] + '/' + r['ключ'] for r in read_tsv(p) if not r.get('ошибка')}


def appender(p, head):
    new = not os.path.exists(p)
    f = open(p, 'a', encoding='utf-8', newline='')
    w = csv.writer(f, delimiter='\t')
    if new:
        w.writerow(head)
    return f, w


# ---------------------------------------------------------------- список
def step_list():
    import генератор as G
    from образец_f5 import clean_en
    from сопоставить import load_lines
    os.makedirs(OUT, exist_ok=True)
    female = G.female_voices()
    en = dict(load_lines('dlc/dlc_01/0020'))
    en.update(load_lines('0020'))
    seen, out = set(), []
    for pack, fn in (('игра', 'реплики.tsv'), ('dlc', 'реплики-dlc.tsv')):
        for r in csv.DictReader(open(os.path.join(HERE, fn), encoding='utf-8'), delimiter='\t'):
            v, k = r['голос'], r['ключ']
            if not v or (v, k) in seen:
                continue
            ogg = os.path.join(DONE, v, k + '.ogg')
            if not os.path.exists(ogg):
                continue
            text = G.ru_text(r, female)
            if text.strip() in ('', '-'):
                continue
            seen.add((v, k))
            stem = (v + '_' + k).lower() + '.wem'
            o = next((os.path.join(ORIG, p, stem) for p in (('dlc', 'игра') if pack == 'dlc' else ('игра', 'dlc'))
                      if os.path.exists(os.path.join(ORIG, p, stem))), '')
            out.append([v, k, pack, text, clean_en(en[k][1]) if k in en else '', o])
    with open(LIST, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['голос', 'ключ', 'пакет', 'текст', 'английский', 'оригинал'])
        w.writerows(out)
    print('реплик с озвучкой: %d (без оригинала: %d)' % (len(out), sum(1 for x in out if not x[5])), flush=True)


# ---------------------------------------------------------------- звук (процессор)
_W = {}


def _init():
    import psutil
    try:
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)       # видео в Chrome не тормозит
    except Exception:
        pass
    os.environ['OMP_NUM_THREADS'] = '1'
    sys.path.insert(0, os.path.join(ROOT, 'инструменты', 'dnsmos'))
    import dnsmos
    _W['dnsmos'] = dnsmos
    os.makedirs(TMP, exist_ok=True)
    _W['tmp'] = os.path.join(TMP, 'o%d.wav' % os.getpid())


def _load16(path):
    import numpy as np
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    w, sr = sf.read(path, dtype='float32', always_2d=True)
    w = w.mean(axis=1)
    if sr != 16000:
        g = gcd(sr, 16000)
        w = resample_poly(w, 16000 // g, sr // g).astype('float32')
    return w, sr


def _decode(wem):
    subprocess.run([VGM, '-o', _W['tmp'], wem], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return _load16(_W['tmp'])[0]


def _f0(w):
    import librosa
    import numpy as np
    if len(w) < 4000:
        return None, None
    f, vf, _ = librosa.pyin(w, fmin=60, fmax=700, sr=16000, frame_length=1024, hop_length=160)
    f = f[vf & ~np.isnan(f)]
    if len(f) < 10:
        return None, None
    st = 12 * np.log2(f / np.median(f))
    cont = np.interp(np.linspace(0, len(st) - 1, 40), np.arange(len(st)), st)
    return float(np.median(f)), cont


def _db(x):
    import numpy as np
    return float(20 * np.log10(max(x, 1e-6)))


def _speech_stats(w):
    """Громкость речи, тишина в начале, самая длинная тишина внутри (кадры 20 мс)."""
    import numpy as np
    hop = 320
    n = len(w) // hop
    if n < 3:
        return -99.0, 0.0, 0.0
    fr = w[:n * hop].reshape(n, hop)
    rms = np.sqrt((fr ** 2).mean(1) + 1e-12)
    peak = rms.max()
    on = rms > peak * 10 ** (-35 / 20)
    idx = np.where(on)[0]
    if not len(idx):
        return -99.0, 0.0, 0.0
    first, last = idx[0], idx[-1]
    loud = _db(float(np.sqrt((fr[first:last + 1] ** 2).mean())))
    gap, best = 0, 0
    for x in on[first:last + 1]:
        gap = 0 if x else gap + 1
        best = max(best, gap)
    return loud, first * 0.02, best * 0.02


def measure(item):
    for _ in range(3):
        r = _measure(item)
        if not r[-1].startswith('MemoryError'):
            return r
        time.sleep(10)
    return r


def _measure(item):
    import numpy as np
    import soundfile as sf
    import интонация as I
    v, k, text, orig = item
    wait_game()         # каждый процесс сам ждёт, пока закроют игру
    ogg = os.path.join(DONE, v, k + '.ogg')
    try:
        raw, sr0 = sf.read(ogg, dtype='float32', always_2d=True)
        raw = raw.mean(axis=1)
        w, _ = _load16(ogg)
        dur = len(raw) / sr0
        letters = sum(c.isalpha() for c in text)
        peak = float(np.abs(raw).max()) if len(raw) else 0.0
        clip = float((np.abs(raw) > 0.985).mean()) if len(raw) else 0.0
        tail = float(np.abs(raw[-int(0.02 * sr0):]).max()) if len(raw) else 0.0
        loud, lead, gap = _speech_stats(w)
        f0, cont = _f0(w)
        ds = _W['dnsmos'].score_wave(w, 16000) or {}
        o_dur = o_loud = o_f0 = mel = ''
        if orig:
            ow = _decode(orig)
            o_dur = '%.2f' % (len(ow) / 16000)
            o_loud = '%.1f' % _speech_stats(ow)[0]
            of0, ocont = _f0(ow)
            o_f0 = '%.0f' % of0 if of0 else ''
            mel = '%.2f' % I.similarity(cont, ocont) if cont is not None and ocont is not None else ''
        return [v, k, '%.2f' % dur, o_dur, '%.1f' % (letters / max(dur - lead, 0.3)), '%.3f' % peak, '%.4f' % clip,
                '%.3f' % tail, '%.1f' % loud, o_loud, '%.2f' % lead, '%.2f' % gap, '%.0f' % f0 if f0 else '', o_f0, mel,
                '%.2f' % ds.get('sig', 0), '%.2f' % ds.get('ovr', 0), '']
    except Exception as e:      # noqa: BLE001
        return [v, k] + [''] * 15 + [type(e).__name__ + ': ' + str(e)[:80]]


SOUND_HEAD = ['голос', 'ключ', 'длина', 'длина_ориг', 'букв_с', 'пик', 'перегруз', 'хвост', 'громкость', 'громкость_ориг',
              'тишина_начало', 'тишина_внутри', 'f0', 'f0_ориг', 'мелодия', 'dnsmos_sig', 'dnsmos_ovr', 'ошибка']


def step_sound():
    from multiprocessing import Pool
    rows = read_tsv(LIST)
    have = done_tags(SOUND)
    todo = [(r['голос'], r['ключ'], r['текст'], r['оригинал']) for r in rows if r['голос'] + '/' + r['ключ'] not in have]
    todo = todo[:int(os.environ.get('DUB_LIMIT', '0')) or None]     # проба на части
    n, d0 = len(rows), len(have)
    # 8, не 12: видеокарточная часть держит ~15 ГБ памяти, при 12 процессах кончалась подкачка (12.12.2026)
    workers = int(os.environ.get('DUB_CPU', '6'))   # 6: при 8 + распознавании кончилась подкачка (13.12.2026)
    print('звук: всего %d, уже %d, осталось %d, процессов %d' % (n, d0, len(todo), workers), flush=True)
    f, w = appender(SOUND, SOUND_HEAD)
    t0, i = time.time(), d0
    with Pool(workers, initializer=_init) as pool:
        for res in pool.imap_unordered(measure, todo, chunksize=8):
            w.writerow(res)
            i += 1
            if i % 200 == 0:
                f.flush()
                bar(i, n, 'звук: %d из %d' % (i, n), t0, d0)
            if stopped():
                pool.terminate()
                break
    f.close()
    bar(i, n, 'звук: %d из %d' % (i, n), t0, d0)


# ---------------------------------------------------------------- gpu
GPU_HEAD = ['голос', 'ключ', 'беда', 'распознано', 'p_en', 'тембр_к_ориг', 'ошибка']


def step_gpu():
    import numpy as np
    import torch
    from concurrent.futures import ThreadPoolExecutor
    from transformers import AutoFeatureExtractor, WavLMForXVector
    import проверка as P
    rows = read_tsv(LIST)
    have = done_tags(GPU)
    todo = [r for r in rows if r['голос'] + '/' + r['ключ'] not in have]
    todo = todo[:int(os.environ.get('DUB_LIMIT', '0')) or None]
    n, d0 = len(rows), len(have)
    print('gpu: всего %d, уже %d, осталось %d' % (n, d0, len(todo)), flush=True)
    asr = P.Asr()
    tok = asr.proc.tokenizer
    sot = tok.convert_tokens_to_ids('<|startoftranscript|>')
    l_en, l_ru = tok.convert_tokens_to_ids('<|en|>'), tok.convert_tokens_to_ids('<|ru|>')
    lang_ids = [i for t, i in tok.get_vocab().items() if len(t) <= 9 and t.startswith('<|') and t.endswith('|>')
                and t[2:-2].isalpha() and t[2:-2].islower() and len(t[2:-2]) <= 3]
    fx = AutoFeatureExtractor.from_pretrained('microsoft/wavlm-base-plus-sv')
    sv = WavLMForXVector.from_pretrained('microsoft/wavlm-base-plus-sv').to('cuda').eval()
    os.makedirs(TMP, exist_ok=True)

    def load(r):
        import soundfile as sf
        from math import gcd
        from scipy.signal import resample_poly
        w, tl = P.load16(os.path.join(DONE, r['голос'], r['ключ'] + '.ogg'), True)
        o = None
        if r['оригинал']:
            tmp = os.path.join(TMP, 'g_%s.wav' % (abs(hash(r['ключ'])) % 10 ** 8))
            subprocess.run([VGM, '-o', tmp, r['оригинал']], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(tmp):
                a, sr = sf.read(tmp, dtype='float32', always_2d=True)
                os.remove(tmp)
                a = a.mean(1)
                g = gcd(sr, 16000)
                o = resample_poly(a, 16000 // g, sr // g).astype('float32') if sr != 16000 else a
        return w, tl, o

    def xvec(waves):
        inp = fx([x[:16000 * 12] for x in waves], sampling_rate=16000, return_tensors='pt', padding=True)
        with torch.inference_mode():
            e = sv(**{k: t.to('cuda') for k, t in inp.items()}).embeddings
        return torch.nn.functional.normalize(e, dim=-1).cpu().numpy()

    f, wr = appender(GPU, GPU_HEAD)
    B, t0, i = 16, time.time(), d0
    pool = ThreadPoolExecutor(6)
    nxt = pool.map(load, todo[:B])
    for s in range(0, len(todo), B):
        wait_game()
        if stopped():
            break
        part = todo[s:s + B]
        loaded = list(nxt)
        if s + B < len(todo):
            nxt = pool.map(load, todo[s + B:s + 2 * B])
        tg = time.time()
        try:
            waves = [w for w, _, _ in loaded]
            feats = asr.proc(waves, sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
            with torch.inference_mode():
                enc = asr.model.model.encoder(feats)
                # язык — по началу (до 1,5 с, не больше половины): английский кусок в начале на всю реплику не виден
                heads = [x[:min(24000, max(len(x) // 2, 8000))] for x in waves]
                fh = asr.proc(heads, sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
                dec = asr.model(encoder_outputs=asr.model.model.encoder(fh),
                                decoder_input_ids=torch.full((len(part), 1), sot, device='cuda'))
                lg = dec.logits[:, -1, :].float()
                pl = torch.softmax(lg[:, lang_ids], dim=-1)
                pos = {t: j for j, t in enumerate(lang_ids)}
                p_en = pl[:, pos[l_en]].cpu().numpy()
                ids = asr.model.generate(encoder_outputs=enc, language='ru', task='transcribe', max_new_tokens=160)
            heard = asr.proc.batch_decode(ids, skip_special_tokens=True)
            pairs = [(j, o) for j, (_, _, o) in enumerate(loaded) if o is not None and len(o) > 8000]
            sims = {}
            if pairs:
                ed = xvec([waves[j] for j, _ in pairs])
                eo = xvec([o for _, o in pairs])
                for (j, _), a, b in zip(pairs, ed, eo):
                    sims[j] = float((a * b).sum())
            for j, (r, (w, tl, o)) in enumerate(zip(part, loaded)):
                h = heard[j].strip()
                wr.writerow([r['голос'], r['ключ'], P.verdict(r['текст'], h, tl), h, '%.3f' % p_en[j],
                             '%.3f' % sims[j] if j in sims else '', ''])
        except Exception as e:      # noqa: BLE001
            for r in part:
                wr.writerow([r['голос'], r['ключ'], '', '', '', '', type(e).__name__ + ': ' + str(e)[:80]])
        f.flush()
        el = time.time() - tg
        if LOAD < 1:
            time.sleep(el * (1 - LOAD) / LOAD)
        i += len(part)
        if (s // B) % 10 == 0:
            bar(i, n, 'распознавание и тембр: %d из %d' % (i, n), t0, d0)
    f.close()
    bar(i, n, 'распознавание и тембр: %d из %d' % (i, n), t0, d0)


# ---------------------------------------------------------------- отчёт
CATS = [  # (папка, что это)
    ('английский прорвался', 'Whisper записал английские слова, а в тексте их нет — модель проговорила кусок оригинала'),
    ('распознавание', 'Whisper не расслышал текст (почти совпавшие — «понравилось/понравилась», «пялиться/пялится» — отсеяны): '
                      'начало — лишнее в начале, конец — съеден конец, текст — другие слова, обрыв — оборвано'),
    ('английский в начале', 'в первых 1,5 с Whisper уверенно (>0,9) слышит английский; реплики с междометия '
                            '(«Эй», «Хм», «Ах»…) и с имени «Клифф» отсеяны'),
    ('чужой голос', 'тембр далеко от своего английского оригинала (сильнее, чем у остальных реплик этого голоса)'),
    ('высоко или низко', 'высота заметно не та, что обычно у этого голоса относительно оригинала (сбои замера — '
                         'ровно октава, края диапазона — отсеяны)'),
    ('темп', 'тараторит (больше 17 букв/с) или тянет (меньше 7 букв/с)'),
    ('громкость', 'намного громче или тише оригинала, перегруз'),
    ('тишина', 'долгая пауза внутри или в начале'),
    ('металл', 'DNSMOS: естественность голоса заметно ниже, чем у остальных реплик голоса'),
    ('мелодия', 'вопрос: линия тона противоположна оригиналу (вопрос звучит не как вопрос)'),
]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _robust(vals):
    import numpy as np
    a = np.array([v for v in vals if v is not None], dtype=float)
    if len(a) < 8:
        return None, None
    med = float(np.median(a))
    mad = float(np.median(np.abs(a - med))) * 1.4826 or 1e-6
    return med, mad


def _norm(s):
    import re
    s = re.sub(r'[^а-яa-z0-9]', '', s.lower().replace('ё', 'е'))
    return re.sub(r'(.)\1+', r'\1', s)


# первое слово-междометие или имя: Whisper принимает их за английский (12.12.2026: 620 из 1663 таких)
_EN_OK = set('эй хм о ха а да ох ага ах уф ай ну э ого ух хи ой хе эх м мм кхм тьфу ура эге угу фу пф хах ха-ха '
             'хе-хе хи-хи ох-ох ай-ай клифф'.split())


def flags_for(rows):
    """{(голос, ключ): [(категория, сила, пояснение)]} по таблицам звук/gpu."""
    import collections
    import difflib
    import math
    import re
    import statistics
    text = {(r['голос'], r['ключ']): r['текст'] for r in rows}
    snd = {}
    for r in read_tsv(SOUND):
        if not r.get('ошибка'):
            snd[(r['голос'], r['ключ'])] = r
    gpu = {}
    for r in read_tsv(GPU):
        if not r.get('ошибка'):
            gpu[(r['голос'], r['ключ'])] = r
    by_voice = collections.defaultdict(list)
    for r in rows:
        by_voice[r['голос']].append((r['голос'], r['ключ']))
    out = collections.defaultdict(list)
    for v, keys in by_voice.items():
        tim = _robust([_f(gpu.get(t, {}).get('тембр_к_ориг')) for t in keys])
        sig = _robust([_f(snd.get(t, {}).get('dnsmos_sig')) for t in keys])
        dl = _robust([(_f(snd[t]['громкость']) - _f(snd[t]['громкость_ориг']))
                      for t in keys if t in snd and _f(snd[t]['громкость']) is not None
                      and _f(snd[t]['громкость_ориг']) is not None])
        # высота: сдвиг к оригиналу в октавах, обычный для голоса (только надёжные замеры 70–500 Гц)
        pit = {}
        for t in keys:
            s = snd.get(t)
            a, b = (_f(s['f0']), _f(s['f0_ориг'])) if s else (None, None)
            if a and b and 70 <= a <= 500 and 70 <= b <= 500:
                pit[t] = (math.log2(a / b), math.log2(a))
        p_med = (statistics.median(x for x, _ in pit.values()), statistics.median(y for _, y in pit.values())) \
            if len(pit) >= 8 else None
        for t in keys:
            g, s = gpu.get(t), snd.get(t)
            if g:
                txt = text[t]
                leak = len(re.findall(r'[A-Za-z]{2,}', g['распознано'])) >= 2 and not re.search(r'[A-Za-z]', txt)
                if leak:
                    out[t].append(('английский прорвался', 10, 'слышно: %s' % g['распознано']))
                if g['беда'] and not leak:
                    sim = difflib.SequenceMatcher(None, _norm(txt), _norm(g['распознано'])).ratio()
                    if sim < 0.8:
                        out[t].append(('распознавание', 10 - sim * 10, '%s; слышно: %s' % (g['беда'], g['распознано'])))
                pe = _f(g['p_en'])
                w = re.findall(r'[а-яё]+(?:-[а-яё]+)?', txt.lower())
                if pe is not None and pe > 0.9 and not leak and w and w[0] not in _EN_OK \
                        and not txt.lstrip().startswith(('*', '…', '.')):
                    out[t].append(('английский в начале', pe * 10, 'вероятность английского %.2f' % pe))
                tv = _f(g['тембр_к_ориг'])
                sd = _f(s['длина']) if s else None
                if tv is not None and tim[0] is not None and sd and sd >= 1.5:   # короче — x-vector не надёжен
                    z = (tv - tim[0]) / tim[1]
                    if z < -4 and tv < tim[0] - 0.12:
                        out[t].append(('чужой голос', -z, 'похожесть на оригинал %.2f (обычно у голоса %.2f)' % (tv, tim[0])))
            if not s:
                continue
            f0, of0, dur, lps = _f(s['f0']), _f(s['f0_ориг']), _f(s['длина']), _f(s['букв_с'])
            if t in pit and p_med:
                d, own = pit[t][0] - p_med[0], pit[t][1] - p_med[1]
                # > ×1,5 к обычному сдвигу голоса, сама высота необычна для голоса, и это не скачок ровно на октаву
                if 0.6 < abs(d) < 1.3 and abs(own) > 0.5 and abs(abs(d) - 1) > 0.12:   # ×2,5 и больше — сбой
                    out[t].append(('высоко или низко', abs(d) * 10,
                                   'высота %.0f Гц, у оригинала %.0f (×%.2f, обычно у голоса ×%.2f)'
                                   % (f0, of0, f0 / of0, 2 ** p_med[0])))
            letters = sum(c.isalpha() for c in text[t])
            # медленно — только длинный текст без многоточий: «Ох...», «Раз... два...» тянутся по делу
            slow = lps is not None and lps < 7 and letters >= 20 and '...' not in text[t] and '…' not in text[t]
            if lps and dur and dur > 1.2 and (lps > 17 or slow):
                out[t].append(('темп', abs(lps - 12.5), '%.1f букв/с' % lps))
            lo, olo = _f(s['громкость']), _f(s['громкость_ориг'])
            if lo is not None and olo is not None and dl[0] is not None:
                d = lo - olo
                if abs(d - dl[0]) > 9:
                    out[t].append(('громкость', abs(d - dl[0]) / 2, 'громкость %+.0f дБ к оригиналу (обычно у голоса %+.0f)' % (d, dl[0])))
            if (_f(s['перегруз']) or 0) > 0.002:
                out[t].append(('громкость', 8, 'перегруз %.1f%% отсчётов' % (100 * _f(s['перегруз']))))
            gi, le = _f(s['тишина_внутри']) or 0, _f(s['тишина_начало']) or 0
            if gi > 1.2 or le > 0.7:
                out[t].append(('тишина', max(gi, le) * 3, 'пауза внутри %.1f с, в начале %.1f с' % (gi, le)))
            sv = _f(s['dnsmos_sig'])
            if sv and sig[0] is not None and dur and dur >= 1.5:     # на коротких DNSMOS врёт
                z = (sv - sig[0]) / sig[1]
                if z < -3.5 and sv < 3.0:
                    out[t].append(('металл', -z, 'DNSMOS %.2f (обычно у голоса %.2f)' % (sv, sig[0])))
            m = _f(s['мелодия'])
            # только вопросы: у обычных фраз русская и английская линия тона и так разные (1389 шт., 12.12.2026)
            if m is not None and -0.995 < m < -0.6 and dur and dur > 1.5 and text[t].rstrip(' .»"').endswith('?'):
                out[t].append(('мелодия', -m * 10, 'похожесть мелодии %.2f' % m))
    return out


def step_report():
    import shutil
    rows = read_tsv(LIST)
    info = {(r['голос'], r['ключ']): r for r in rows}
    fl = flags_for(rows)
    with open(os.path.join(OUT, 'отчёт.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['голос', 'ключ', 'категория', 'сила', 'пояснение', 'текст', 'английский'])
        for t, lst in sorted(fl.items()):
            for c, sc, why in lst:
                w.writerow([t[0], t[1], c, '%.1f' % sc, why, info[t]['текст'], info[t]['английский']])
    per = {c: sorted(((sc, t, why) for t, lst in fl.items() for cc, sc, why in lst if cc == c), reverse=True)
           for c, _ in CATS}
    lines = ['Большая проверка: всего реплик %d, с замечаниями %d.' % (len(rows), len(fl)), '']
    for c, what in CATS:
        lines.append('%-22s %6d  — %s' % (c, len(per[c]), what))
    print('\n'.join(lines), flush=True)
    dst = os.path.join(ROOT, 'Примеры', 'Большая проверка')
    if '--прослушка' in sys.argv:
        n_each = 25
        if os.path.isdir(dst):      # старая прослушка — в Корзину (номера папок могли сдвинуться)
            old = os.path.join(r'D:\Claude\Корзина', 'большая-проверка', 'прослушка-' + time.strftime('%m%d-%H%M'))
            os.makedirs(os.path.dirname(old), exist_ok=True)
            shutil.move(dst, old)
        for ci, (c, what) in enumerate(CATS, 1):
            if not per[c]:
                continue
            d = os.path.join(dst, '%02d %s' % (ci, c))
            os.makedirs(d, exist_ok=True)
            notes = [what, '']
            for i, (sc, t, why) in enumerate(per[c][:n_each], 1):
                r = info[t]
                subprocess.run([VGM, '-o', os.path.join(d, '%02d — 0 оригинал.wav' % i), r['оригинал']],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                shutil.copyfile(os.path.join(DONE, t[0], t[1] + '.ogg'), os.path.join(d, '%02d — 1 сейчас.ogg' % i))
                notes.append('%02d. %s / %s\n    %s\n    EN: %s\n    RU: %s' % (i, t[0], t[1], why, r['английский'], r['текст']))
            open(os.path.join(d, 'список.txt'), 'w', encoding='utf-8').write('\n\n'.join(notes) + '\n')
        open(os.path.join(dst, 'итог.txt'), 'w', encoding='utf-8').write(
            '\n'.join(lines) + '\n\nВ каждой папке — до %d самых сильных случаев: 0 оригинал, 1 сейчас, список.txt.\n'
            'Полный список — дубляж-готово\\большая-проверка\\отчёт.tsv.\n' % n_each)


# ---------------------------------------------------------------- ударения (только текст)
def step_stress():
    """Все омографы RUAccent (слова с двумя ударениями: стОит/стоИт, зАмок/замОк…) — как их озвучил наш текст.
    Пишет ударения-омографы.tsv: слово, вариант ударения, сколько раз, примеры (голос/ключ). Слушать по
    словам, где вариантов два и оба встречаются, — там ошибка контекста вероятнее всего."""
    import collections
    import re
    import генератор as G
    from ruaccent import RUAccent
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    om = set(w.lower() for w in acc.omographs)
    rows = read_tsv(LIST)
    rows = rows[:int(os.environ.get('DUB_LIMIT', '0')) or None]
    seen_text = {}
    cnt = collections.defaultdict(collections.Counter)
    ex = collections.defaultdict(list)
    t0 = time.time()
    for i, r in enumerate(rows):
        t = r['текст']
        if t not in seen_text:
            seen_text[t] = G.fix_vse(t, acc.process_all(t))
        st = seen_text[t]
        for w in re.findall(r"[А-Яа-яЁё+]+", st):
            base = w.replace('+', '').lower()
            if base in om and '+' in w:
                cnt[base][w.lower()] += 1
                if len(ex[(base, w.lower())]) < 6:
                    ex[(base, w.lower())].append(r['голос'] + '/' + r['ключ'])
        if i % 2000 == 0:
            bar(i, len(rows), 'ударения: %d из %d' % (i, len(rows)), t0)
    with open(os.path.join(OUT, 'ударения-омографы%s.tsv' % ('-проба' if os.environ.get('DUB_LIMIT') else '')), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['слово', 'вариант', 'раз', 'вариантов_у_слова', 'всего_у_слова', 'примеры'])
        for base, c in sorted(cnt.items(), key=lambda x: -sum(x[1].values())):
            for var, n in c.most_common():
                w.writerow([base, var, n, len(c), sum(c.values()), ' '.join(ex[(base, var)])])
    print('омографов в тексте: %d слов, %d употреблений' % (len(cnt), sum(sum(c.values()) for c in cnt.values())),
          flush=True)


# ---------------------------------------------------------------- что на самом деле сказано в оригинале
EN_HEARD = os.path.join(OUT, 'англ-звук.tsv')
EN_HEAD = ['голос', 'ключ', 'слышно', 'нет_речи', 'ошибка']


def step_en():
    """Whisper по-английски на всех оригиналах (12.12.2026): субтитр часто не совпадает со звуком — смех без слов,
    другая фраза. F5 получал субтитр как текст образца и проговаривал английский или чушь (Anatoly, папки 02–06)."""
    import numpy as np
    import torch
    from concurrent.futures import ThreadPoolExecutor
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    import проверка as P
    rows = [r for r in read_tsv(LIST) if r['оригинал']]
    have = done_tags(EN_HEARD)
    todo = [r for r in rows if r['голос'] + '/' + r['ключ'] not in have]
    todo = todo[:int(os.environ.get('DUB_LIMIT', '0')) or None]
    n, d0 = len(rows), len(have)
    print('англ: всего %d, уже %d, осталось %d' % (n, d0, len(todo)), flush=True)
    asr = P.Asr()
    tok = asr.proc.tokenizer
    sot = tok.convert_tokens_to_ids('<|startoftranscript|>')
    nosp = tok.convert_tokens_to_ids('<|nospeech|>')
    os.makedirs(TMP, exist_ok=True)

    def load(r):
        tmp = os.path.join(TMP, 'e_%s.wav' % (abs(hash(r['голос'] + r['ключ'])) % 10 ** 9))
        subprocess.run([VGM, '-o', tmp, r['оригинал']], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        a, sr = sf.read(tmp, dtype='float32', always_2d=True)
        os.remove(tmp)
        a = a.mean(1)
        g = gcd(sr, 16000)
        return resample_poly(a, 16000 // g, sr // g).astype('float32') if sr != 16000 else a

    f, wr = appender(EN_HEARD, EN_HEAD)
    B, t0, i = 16, time.time(), d0
    pool = ThreadPoolExecutor(6)
    nxt = pool.map(lambda r: _safe(load, r), todo[:B])
    for s in range(0, len(todo), B):
        wait_game()
        if stopped():
            break
        part = todo[s:s + B]
        loaded = list(nxt)
        if s + B < len(todo):
            nxt = pool.map(lambda r: _safe(load, r), todo[s + B:s + 2 * B])
        tg = time.time()
        ok = [j for j, w in enumerate(loaded) if isinstance(w, np.ndarray) and len(w) > 1600]
        for j, w in enumerate(loaded):
            if j not in ok:
                wr.writerow([part[j]['голос'], part[j]['ключ'], '', '', str(w)[:80] if not isinstance(w, np.ndarray)
                             else ''])
        try:
            if ok:
                waves = [loaded[j][:16000 * 30] for j in ok]
                feats = asr.proc(waves, sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
                with torch.inference_mode():
                    enc = asr.model.model.encoder(feats)
                    dec = asr.model(encoder_outputs=enc, decoder_input_ids=torch.full((len(ok), 1), sot, device='cuda'))
                    p_ns = torch.softmax(dec.logits[:, -1, :].float(), dim=-1)[:, nosp].cpu().numpy()
                    ids = asr.model.generate(encoder_outputs=enc, language='en', task='transcribe', max_new_tokens=160)
                heard = asr.proc.batch_decode(ids, skip_special_tokens=True)
                for jj, j in enumerate(ok):
                    wr.writerow([part[j]['голос'], part[j]['ключ'], heard[jj].strip(), '%.3f' % p_ns[jj], ''])
        except Exception as e:      # noqa: BLE001
            for j in ok:
                wr.writerow([part[j]['голос'], part[j]['ключ'], '', '', type(e).__name__ + ': ' + str(e)[:80]])
        f.flush()
        el = time.time() - tg
        if LOAD < 1:
            time.sleep(el * (1 - LOAD) / LOAD)
        i += len(part)
        if (s // B) % 10 == 0:
            bar(i, n, 'английские оригиналы: %d из %d' % (i, n), t0, d0)
    f.close()
    bar(i, n, 'английские оригиналы: %d из %d' % (i, n), t0, d0)


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:      # noqa: BLE001
        return type(e).__name__ + ': ' + str(e)


if __name__ == '__main__':
    {'список': step_list, 'звук': step_sound, 'gpu': step_gpu, 'отчёт': step_report, 'ударения': step_stress,
     'англ': step_en}[sys.argv[1]]()
