# -*- coding: utf-8 -*-
"""Переозвучить подозрительные фразы скана новым подбором и разложить на слух (27.11.2026).

Берёт из Корзина\\скан-голосов\\<пакет>\\скан.tsv худшую фразу каждого голоса с баллом > 0.6,
озвучивает заново (генератор.dub_line с проверкой высоты и у общего образца) и кладёт в
голоса-клон\\сравнение\\подозрительные голоса\\: «NN голос — 0 оригинал / 1 было / 2 исправлено»,
тексты.txt — высота и что выбрано. DUB_PACK=dlc — DLC (номера продолжаются). В игру не пишет.
"""
import csv
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import soundfile as sf          # noqa: E402
import архив as A               # noqa: E402
import подбор as S              # noqa: E402
from сопоставить import load_lines   # noqa: E402

PACK = 'dlc' if A.DLC else 'игра'
SCAN = os.path.join(r'D:\Claude\Корзина\скан-голосов', PACK)
OUT = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'подозрительные голоса')
LIMIT = 0.6


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = [r for r in csv.DictReader(open(os.path.join(SCAN, 'скан.tsv'), encoding='utf-8'), delimiter='\t') if r['взят']]
    worst = {}
    for r in rows:
        r['балл'] = float(r['балл'])
        if r['балл'] > LIMIT and (r['голос'] not in worst or r['балл'] > worst[r['голос']]['балл']):
            worst[r['голос']] = r
    todo = sorted(worst.values(), key=lambda r: -r['балл'])
    start = len([f for f in os.listdir(OUT) if f.endswith('0 оригинал.wav')])
    print('%s: подозрительных голосов %d' % (PACK, len(todo)), flush=True)
    lines = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t') if r['голос']]
    by_voice = {}
    for r in lines:
        by_voice.setdefault(r['голос'], []).append(r)
    en = load_lines(A.EN)
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    asr = P.Asr()
    report = []
    for i, s in enumerate(todo):
        v, k = s['голос'], s['ключ']
        n = '%02d %s%s' % (start + i + 1, v, ' (DLC)' if PACK == 'dlc' else '')
        src = os.path.join(SCAN, v)
        shutil.copyfile(os.path.join(src, s['фраза'] + ' — оригинал.wav'), os.path.join(OUT, n + ' — 0 оригинал.wav'))
        shutil.copyfile(os.path.join(src, s['фраза'] + ' — дубляж.ogg'), os.path.join(OUT, n + ' — 1 было.ogg'))
        rd = os.path.join(G.REFS, v)
        persona = (os.path.join(rd, 'ref.wav'), open(os.path.join(rd, 'ref.txt'), encoding='utf-8').read().strip())
        kit = G.Kit(v, by_voice[v], en, by_stem)
        e = by_stem.get((v + '_' + k).lower())
        text = G.clean_ru(s['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        wav, sr, why = G.dub_line(tts, asr, kit, persona, e, k, en, text, stressed)
        sf.write(os.path.join(OUT, n + ' — 2 исправлено.ogg'), wav, sr, format='OGG', subtype='VORBIS')
        fd = S.f0(wav, sr)
        fo = float(s['оригинал Гц'])
        report.append('%s  [%s]\n  RU: %s\n  высота: оригинал %.0f Гц, было %s Гц, стало %.0f Гц\n  подбор: %s\n' % (
            n, s['пол'], text, fo, s['дубль Гц'], fd, why))
        print('%s  %.0f → было %s → стало %.0f Гц' % (n, fo, s['дубль Гц'], fd), flush=True)
    with open(os.path.join(OUT, 'тексты.txt'), 'a', encoding='utf-8') as f:
        if not start:
            f.write('Подозрительные голоса из скана всех голосов (27.11.2026). У каждого: 0 оригинал, '
                    '1 было (как подобрал генератор до правки), 2 исправлено (общий образец тоже\n'
                    'проверяется по высоте, ещё два дубля). Номер — по степени подозрительности.\n\n')
        f.write('\n'.join(report) + '\n')


if __name__ == '__main__':
    main()
