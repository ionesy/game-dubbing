# -*- coding: utf-8 -*-
"""Поиск голосов, которые новый генератор портит (27.11.2026).

Anatoly: «найти и другие голоса, которые слишком высокие или хриплые или искажённые,
и дать послушать». Надёжной автоматической меры «хрипа» нет (проверено: HNR и
кодировщик голоса хриплую солдатку от одобренных не отличают), поэтому собираем
подозрительных по нескольким признакам сразу и отдаём на слух:
  • дубль выше оригинала (F0) — главный признак, он работал на пробах;
  • тембр дубля дальше от голоса персонажа, чем оригинал (кодировщик Chatterbox VE);
  • подбор не нашёл годного дубля по реплике и ушёл в общий образец;
  • сколько дублей подряд вышли «высоко».
По 2 фразы на голос (эмоциональная и спокойная, оригинал 1,5–6 с). Файлы — в
Корзина\\скан-голосов\\<пакет>\\, итог — скан.tsv там же. В игру не пишет.
Запуск: .venv-gpu\\Scripts\\python.exe дубляж\\скан_голосов.py   (DUB_PACK=dlc — DLC)
"""
import csv
import glob
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import torch                    # noqa: E402
import архив as A               # noqa: E402
import подбор as S              # noqa: E402
from образцы_голосов import decode, wav_seconds   # noqa: E402
from сопоставить import load_lines                # noqa: E402
from чистый_образец import build_ref              # noqa: E402

PACK = 'dlc' if A.DLC else 'игра'
OUT = os.path.join(r'D:\Claude\Корзина\скан-голосов', PACK)
RES = os.path.join(OUT, 'скан.tsv')
LOAD = float(os.environ.get('DUB_LOAD', '0.7'))


class VE:
    def __init__(self):
        import librosa
        sys.path.insert(0, os.path.join(G.ROOT, '.venv-chatterbox', 'Lib', 'site-packages', 'chatterbox', 'models'))
        from voice_encoder import VoiceEncoder
        self.librosa = librosa
        self.m = VoiceEncoder()
        p = glob.glob(os.path.join(G.ROOT, 'голоса', 'hf', 'hub', 'models--ResembleAI--chatterbox',
                                   'snapshots', '*', 've.pt'))[0]
        self.m.load_state_dict(torch.load(p, map_location='cpu'))
        self.m.eval().cuda()

    def __call__(self, paths):
        ws = [self.librosa.load(p, sr=16000)[0] for p in paths]
        e = self.m.embeds_from_wavs(ws, sample_rate=16000, as_spk=False)
        return e / np.linalg.norm(e, axis=1, keepdims=True)


def pick_lines(rv, en, by_stem, tmp):
    """Эмоциональная (! или ?) и спокойная (.) реплика с оригиналом 1,5–6 с."""
    got = {}
    for r in rv:
        t = r['текст'].strip()
        if r['ключ'] not in en or '{' in t or '<' in t or not 15 <= len(t) <= 90:
            continue
        kind = 'эмоц' if t.endswith(('!', '?', '!?', '?!')) else 'спок' if t.endswith('.') and not t.endswith('...') else ''
        if not kind or kind in got:
            continue
        e = by_stem.get((r['голос'] + '_' + r['ключ']).lower())
        if not e:
            continue
        p = os.path.join(tmp, 'o.wav')
        decode(e, p)
        if 1.5 <= wav_seconds(p) <= 6.0:
            got[kind] = (r, e)
        if len(got) == 2:
            break
    return list(got.items())


def main():
    os.makedirs(OUT, exist_ok=True)
    done = set()
    if os.path.exists(RES):
        done = {l.split('\t')[0] for l in open(RES, encoding='utf-8').read().splitlines()[1:]}
    else:
        with open(RES, 'w', encoding='utf-8') as f:
            f.write('голос\tпол\tфраза\tключ\tбалл\tоригинал Гц\tдубль Гц\tтембр оригинала\tтембр дубля\t'
                    'взят\tвысоких дублей\tтекст\tподбор\n')
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t') if r['голос']]
    by_voice = {}
    for r in rows:
        by_voice.setdefault(r['голос'], []).append(r)
    voices = sorted(v for v in by_voice if v not in done)
    print('голосов %d, осталось %d' % (len(by_voice), len(voices)), flush=True)
    en = load_lines(A.EN)
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    model = G.Model()
    asr, ve = None, None
    tmp = os.path.join(OUT, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    t0 = time.time()
    for n, v in enumerate(voices):
        if G.game_running():
            model.free(); asr = ve = None; torch.cuda.empty_cache()
            print('запущена игра — пауза', flush=True)
            while G.game_running():
                time.sleep(15)
            print('игра закрыта — продолжаю', flush=True)
        rv = by_voice[v]
        lines = pick_lines(rv, en, by_stem, tmp)
        if not lines:
            with open(RES, 'a', encoding='utf-8') as f:
                f.write('%s\t\tнет фраз\t\t0\t\t\t\t\t\t\t\t\n' % v)
            continue
        ref_dir = os.path.join(G.REFS, v)
        if not os.path.exists(os.path.join(ref_dir, 'ref.wav')) and not build_ref(v, ref_dir, en, rv, by_stem):
            with open(RES, 'a', encoding='utf-8') as f:
                f.write('%s\t\tнет образца\t\t0\t\t\t\t\t\t\t\t\n' % v)
            continue
        persona = (os.path.join(ref_dir, 'ref.wav'), open(os.path.join(ref_dir, 'ref.txt'), encoding='utf-8').read().strip())
        kit = G.Kit(v, rv, en, by_stem)
        tts = model.load()
        if asr is None:
            asr, ve = P.Asr(), VE()
        d = os.path.join(OUT, v)
        os.makedirs(d, exist_ok=True)
        # голос персонажа для сравнения тембра — 6 его фраз
        clips = []
        for r in rv:
            e = by_stem.get((v + '_' + r['ключ']).lower())
            if e and r['ключ'] in en:
                p = os.path.join(tmp, 's%d.wav' % len(clips))
                decode(e, p)
                if 2 <= wav_seconds(p) <= 6:
                    clips.append(p)
            if len(clips) >= 6:
                break
        spk = ve(clips).mean(0) if clips else None
        out = []
        for kind, (r, e) in lines:
            ti = time.time()
            text = G.clean_ru(r['текст'])
            stressed = G.fix_vse(text, acc.process_all(text))
            try:
                wav, sr, why = G.dub_line(tts, asr, kit, persona, e, r['ключ'], en, text, stressed)
            except Exception as ex:     # одна сбойная фраза не должна ронять весь скан
                print('ошибка %s/%s: %r' % (v, r['ключ'], ex), flush=True)
                continue
            o = os.path.join(d, kind + ' — оригинал.wav')
            decode(e, o)
            dp = os.path.join(d, kind + ' — дубляж.ogg')
            sf.write(dp, wav, sr, format='OGG', subtype='VORBIS')
            fo, fd = S.f0_file(o), S.f0(wav, sr)
            so = sd = 0.0
            if spk is not None:
                E = ve([o, dp])
                so, sd = float(E[0] @ spk), float(E[1] @ spk)
            chosen = why.split('→')[1].split('/')[0] if '→' in why else ''
            n_high = why.count('высоко')
            hi = max(0.0, fd / fo - 1.15) if fo and fd > 200 else 0.0
            drop = max(0.0, so - sd - 0.05)
            score = 2 * hi + 3 * drop + (0.5 if chosen == 'персонаж' and 'реплика' in why else 0) + 0.1 * n_high
            out.append('%s\t%s\t%s\t%s\t%.2f\t%.0f\t%.0f\t%.2f\t%.2f\t%s\t%d\t%s\t%s' % (
                v, r.get('пол', ''), kind, r['ключ'], score, fo, fd, so, sd, chosen, n_high, text, why))
            if LOAD < 1:
                time.sleep((time.time() - ti) * (1 / LOAD - 1))
        with open(RES, 'a', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
        if n % 10 == 0:
            el = time.time() - t0
            print('%d из %d голосов, осталось ~%.0f мин' % (n + 1, len(voices), el / (n + 1) * (len(voices) - n - 1) / 60),
                  flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print('=== скан готов', flush=True)


if __name__ == '__main__':
    main()
