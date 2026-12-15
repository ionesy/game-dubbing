# -*- coding: utf-8 -*-
"""Достаёт английские реплики персонажа (пакет 0006) в WAV для клонирования.

Для каждого голоса: несколько английских фраз → образец тембра
(склейка 8–15 с) и пара русских реплик того же голоса для проверки.
Пишет в голоса-клон\\<голос>\\: en-*.wav, образец.wav, ru.txt.
Только чтение файлов игры.
"""
import csv
import os
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A  # noqa: E402

ROOT = os.path.dirname(HERE)
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
OUT = os.path.join(ROOT, 'голоса-клон')
TMP = r'D:\Claude\Корзина\озвучка-cd\wem'


def wav_seconds(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def decode(entry, dst):
    os.makedirs(TMP, exist_ok=True)
    src = os.path.join(TMP, 'x.wem')
    with open(src, 'wb') as f:
        f.write(A.read_file(entry))
    subprocess.run([VGM, '-o', dst, src], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(voices, per_voice_en=6, per_voice_ru=3):
    rows = list(csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'),
                               delimiter='\t'))
    files, _ = A.read_pamt('0006')
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files
               if f['path'].endswith('.wem')}
    for v in voices:
        mine = [r for r in rows if r['голос'] == v]
        if not mine:
            print(v, '— нет реплик'); continue
        d = os.path.join(OUT, v)
        os.makedirs(d, exist_ok=True)
        # для образца — средние по длине фразы (не крики и не «А?»)
        mine_sorted = sorted(mine, key=lambda r: abs(len(r['текст']) - 70))
        got, total = [], 0.0
        for r in mine_sorted:
            stem = (v + '_' + r['ключ']) if v else r['ключ']
            e = by_stem.get(stem)
            if not e:
                continue
            dst = os.path.join(d, 'en-%02d.wav' % len(got))
            try:
                decode(e, dst)
            except subprocess.CalledProcessError:
                continue
            got.append((dst, r))
            total += wav_seconds(dst)
            if len(got) >= per_voice_en or total >= 15:
                break
        # склейка образца
        with wave.open(got[0][0]) as w0:
            params = w0.getparams()
        with wave.open(os.path.join(d, 'образец.wav'), 'wb') as out:
            out.setparams(params)
            for p, _ in got:
                with wave.open(p) as w:
                    if w.getparams()[:3] == params[:3]:
                        out.writeframes(w.readframes(w.getnframes()))
        used = {r['ключ'] for _, r in got}
        ru = [r for r in mine if r['ключ'] not in used and 30 <= len(r['текст']) <= 160
              and '{' not in r['текст'] and '<' not in r['текст']][:per_voice_ru]
        with open(os.path.join(d, 'ru.txt'), 'w', encoding='utf-8') as f:
            for r in ru:
                f.write(r['ключ'] + '\t' + r['текст'] + '\n')
        print('%-28s реплик %5d, образец %.1f с из %d фраз, пол %s' %
              (v, len(mine), total, len(got), mine[0]['пол']))


if __name__ == '__main__':
    main(sys.argv[1:])
