# -*- coding: utf-8 -*-
"""Образец для F5-моделей: английские реплики персонажа ≤ 11 с + их текст.

F5-TTS (ESpeech, F5-TTS Russian) нужен образец до ~12 с и точный текст того,
что в нём сказано. Текст берём из английских .paloc (пакет 0020).
Пишет голоса-клон\\<голос>\\ref.wav и ref.txt. Только чтение файлов игры.
"""
import csv
import os
import re
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A                   # noqa: E402
from образцы_голосов import decode, wav_seconds, OUT  # noqa: E402
from сопоставить import load_lines  # noqa: E402

MAX_SEC = 11.0


def clean_en(t):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>|\{[^}]*\}', ' ', t)).strip()


def main(voices):
    en = load_lines('0020')
    rows = list(csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'),
                               delimiter='\t'))
    files, _ = A.read_pamt('0006')
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files
               if f['path'].endswith('.wem')}
    for v in voices:
        d = os.path.join(OUT, v)
        used = set()
        if os.path.exists(os.path.join(d, 'ru.txt')):
            used = {l.split('\t')[0] for l in open(os.path.join(d, 'ru.txt'), encoding='utf-8')}
        cand = []
        for r in rows:
            if r['голос'] != v or r['ключ'] in used or r['ключ'] not in en:
                continue
            t = clean_en(en[r['ключ']][1])
            if 25 <= len(t) <= 110 and t[-1:] in '.!?' and '…' not in t:
                cand.append((abs(len(t) - 60), r['ключ'], t))
        cand.sort()
        clips, texts, total = [], [], 0.0
        for _, key, t in cand:
            e = by_stem.get((v + '_' + key) if v else key)
            if not e:
                continue
            dst = os.path.join(d, 'ref-%02d.wav' % len(clips))
            try:
                decode(e, dst)
            except subprocess.CalledProcessError:
                continue
            s = wav_seconds(dst)
            if total + s > MAX_SEC:
                os.remove(dst)
                if total >= 6:
                    break
                continue
            clips.append(dst); texts.append(t); total += s
        with wave.open(clips[0]) as w0:
            params = w0.getparams()
        with wave.open(os.path.join(d, 'ref.wav'), 'wb') as out:
            out.setparams(params)
            for c in clips:
                with wave.open(c) as w:
                    out.writeframes(w.readframes(w.getnframes()))
                    out.writeframes(b'\0' * params.sampwidth * params.nchannels * int(params.framerate * 0.25))
        for c in clips:
            os.remove(c)
        with open(os.path.join(d, 'ref.txt'), 'w', encoding='utf-8') as f:
            f.write(' '.join(texts))
        print('%-22s %.1f с, %d фраз: %s' % (v, total, len(texts), ' '.join(texts)[:90]))


if __name__ == '__main__':
    main(sys.argv[1:])
