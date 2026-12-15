r"""Проба вопросительной интонации (03.12.2026, Anatoly: «многие вопросы звучат как утверждения»).
Генератор берёт первый чистый дубль и на интонацию не смотрит. Здесь для вопросов — 8 дублей по образцу
своего английского оригинала, из чистых выбираем:
  А — мелодия ближе всего к оригиналу (форма линии тона, растянутая на длину фразы);
  Б — сильнее всего поднимается тон к концу фразы.
Рядом — «сейчас» и оригинал. → Примеры\Прослушка 03.12\Вопросы — проба. В дубляж не пишет."""
import os
import random
import re
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

WH = ('что', 'где', 'когда', 'кто', 'почему', 'зачем', 'как', 'какой', 'какая', 'какое', 'какие', 'куда', 'откуда',
      'сколько', 'чей', 'чья', 'чего', 'кого', 'кому', 'чем', 'каким', 'какого', 'отчего')


def contour(w, sr):
    """Линия тона в полутонах от середины, растянутая на 40 точек (только звонкие участки)."""
    import librosa
    from math import gcd
    from scipy.signal import resample_poly
    g = gcd(sr, 16000)
    x = resample_poly(w, 16000 // g, sr // g).astype('float32')
    f, vf, _ = librosa.pyin(x, fmin=60, fmax=600, sr=16000, frame_length=1024, hop_length=160)
    f = f[vf & ~np.isnan(f)]
    if len(f) < 10:
        return None
    st = 12 * np.log2(f / np.median(f))
    return np.interp(np.linspace(0, len(st) - 1, 40), np.arange(len(st)), st)


def rise(c):
    return float(np.mean(c[-8:]) - np.median(c[:32])) if c is not None else -99.0


def sim(a, b):
    if a is None or b is None:
        return -1.0
    return float(np.corrcoef(a, b)[0, 1])


def main():
    import генератор as G
    import soundfile as sf
    sys.path.insert(0, os.path.join(O.ROOT, 'инструменты', 'dnsmos'))
    import dnsmos as M
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = load_lines('0020')
    man = O.manual_set()
    fem = G.female_voices()
    over = set()
    for line in open(os.path.join(O.DUB, 'голоса-правки.tsv'), encoding='utf-8'):
        if line.strip() and not line.startswith('#'):
            over.add(line.split('\t')[0].split(':')[-1].split('/')[0])
    yn, wh = [], []
    for pack, r in O.rows_all():
        v, k = r['голос'], r['ключ']
        if pack != 'игра' or v in over or (v, k) in man or k not in en or not os.path.exists(O.ogg_path(v, k)):
            continue
        t = G.ru_text(r, fem)
        if not (t.endswith('?') and 15 <= len(t) <= 60 and t.count('?') == 1 and clean_en(en[k][1]).endswith('?')):
            continue
        first = re.findall(r'\w+', t.lower())[0]
        (wh if first in WH else yn).append((pack, r))
    random.seed(11)
    pick = random.sample(yn, 6) + random.sample(wh, 3)
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Вопросы — проба')
    os.makedirs(out, exist_ok=True)
    gen = O.Gen()
    lst = []
    for n, (pack, r) in enumerate(pick, 1):
        v, k = r['голос'], r['ключ']
        text = gen.text(r)
        st = gen.stressed(text, en[k][1])
        name = '%d %s' % (n, O.safe(text, 34))
        o = O.decode(O.wem_path(pack, v, k), os.path.join(out, name + ' — оригинал.wav'))
        ow, osr = O.load(o)
        c_o = contour(ow, osr)
        o_sig = M.score_wave(ow, osr)['sig']
        shutil.copy(O.ogg_path(v, k), os.path.join(out, name + ' — сейчас.ogg'))
        cw, csr = O.load(O.ogg_path(v, k))
        c_now = contour(cw, csr)
        good = []
        for cfg, seed in [(2.0, 7), (2.0, 42), (2.0, 123), (2.0, 2024), (3.0, 7), (3.0, 42), (2.0, 5), (2.0, 77)]:
            O.wait_game(G)
            for wav, sr, c, s in gen.takes(o, clean_en(en[k][1]), st, G.target_seconds(len(ow) / osr, st), [(cfg, seed)]):
                if gen.heard_ok(text.replace('Деменисс', 'Деменис'), wav, sr):
                    continue
                if o_sig >= 2.5 and M.score_wave(wav, sr)['sig'] < 2.9:
                    continue
                cc = contour(wav, sr)
                good.append((sim(cc, c_o), rise(cc), wav, sr))
        line = '%d  %s\n   оригинал: подъём в конце %+.1f полутона; сейчас: похожесть %.2f, подъём %+.1f' % (
            n, st, rise(c_o), sim(c_now, c_o), rise(c_now))
        if good:
            a = max(good, key=lambda x: x[0])
            rest = [g for g in good if g is not a] or good
            b = max(rest, key=lambda x: x[1])
            sf.write(os.path.join(out, name + ' — А похоже на оригинал.ogg'), a[2], a[3], format='OGG', subtype='VORBIS')
            sf.write(os.path.join(out, name + ' — Б подъём в конце.ogg'), b[2], b[3], format='OGG', subtype='VORBIS')
            line += '\n   А: похожесть %.2f, подъём %+.1f;  Б: похожесть %.2f, подъём %+.1f  (чистых дублей %d из 8)' % (
                a[0], a[1], b[0], b[1], len(good))
        else:
            line += '\n   чистых дублей нет'
        lst.append(line)
        O.say('вопрос %d: чистых %d' % (n, len(good)))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        'Вопросы: «сейчас» — что стоит, А — мелодия ближе к оригиналу, Б — сильнее подъём тона к концу.\n'
        '1–6 — вопросы без вопросительного слова («Ты серьёзно?»), 7–9 — с вопросительным словом («Где он?»).\n'
        'Похожесть — от −1 до 1 (1 — мелодия как у оригинала). Подъём — на сколько полутонов конец выше середины.\n\n'
        + '\n'.join(lst) + '\n')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
