# -*- coding: utf-8 -*-
"""Проба для 53 и 56 из «подозрительных голосов» + сверка правок в генераторе (27.11.2026).

53 nhw_adult_citizen_4 «Новая эпоха — новый Деменисс! Да здравствует Деменисс!» — крик,
   интонация слабая: дубли по реплике разными seed, не глядя на распознавание (оно
   спотыкается на имени «Деменисс» и браковало все крики).
56 nhm_adult_citizen_6 «Да-а-а-а!! Красава!!! …» — клич в начале неестественный. В английском
   оригинале клича нет («Nice! Good work! …»), его добавил русский перевод: A без клича,
   B клич коротко «Да!», C, D — вся фраза другими seed.
Папка голоса-клон\\сравнение\\правки голосов 2\\. В игру не пишет.
"""
import contextlib
import csv
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import архив as A               # noqa: E402
import подбор as S              # noqa: E402
from образцы_голосов import decode   # noqa: E402
from образец_f5 import clean_en      # noqa: E402
from сопоставить import load_lines   # noqa: E402

OUT = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'правки голосов 2')
SUS = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'подозрительные голоса')
L53 = ('nhw_adult_citizen_4', 'damianstory_1600_dlc_extra_00411', '53 nhw_adult_citizen_4 (DLC)')
L56 = ('nhm_adult_citizen_6', 'damianstory_0000_dlc_npc_03_00473', '56 nhm_adult_citizen_6 (DLC)')


def main():
    os.makedirs(OUT, exist_ok=True)
    en = load_lines('dlc/dlc_01/0020')
    files, _ = A.read_pamt('dlc/dlc_01/0006')
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    rows = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, 'реплики-dlc.tsv'), encoding='utf-8'),
                                                 delimiter='\t') if r['голос'] in (L53[0], L56[0])}
    from ruaccent import RUAccent
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    quiet = lambda *a, **k: None    # noqa: E731
    notes = []

    def make(orig, en_text, text, seed, dst):
        stressed = G.fix_vse(text, acc.process_all(text))
        rf, rt = preprocess_ref_audio_text(orig, en_text, show_info=quiet)
        game = sf.info(orig).duration
        with contextlib.redirect_stdout(io.StringIO()):
            raw, sr, spec = tts.infer(ref_file=rf, ref_text=rt, gen_text=stressed, seed=seed, show_info=quiet,
                                      progress=None, fix_duration=sf.info(rf).duration + G.target_seconds(game, stressed))
        raw = np.asarray(raw, dtype='float32')
        for add in (0.4, 0.7):
            if not S.no_room(raw, sr):
                break
            r2 = S.extend_end(tts, rf, rt, stressed, raw, sr, spec, seed, add=add)
            if r2 is None:
                break
            raw, spec = np.asarray(r2[0], dtype='float32'), r2[1]
        wav = S.trim(raw, sr)
        sf.write(dst, wav, sr)
        notes.append('%s — %.0f Гц, текст: %s' % (os.path.basename(dst), S.f0(wav, sr), text))
        print(notes[-1], flush=True)

    for v, k, name in (L53, L56):
        base = os.path.join(OUT, name)
        orig = base + ' — 0 оригинал.wav'
        decode(by_stem[(v + '_' + k).lower()], orig)
        shutil.copyfile(os.path.join(SUS, name + ' — 2 исправлено.ogg'), base + ' — 1 было.ogg')
        en_text = clean_en(en[k][1])
        text = G.clean_ru(rows[k]['текст'])
        notes.append('%s\n  EN: %s\n  RU: %s' % (name, en_text, text))
        if v == L53[0]:
            for tag, seed in (('A', 42), ('B', 7), ('C', 123), ('D', 2024), ('E', 777)):
                make(orig, en_text, text, seed, '%s — %s дубль %d.wav' % (base, tag, seed))
        else:
            rest = text.split('!!', 1)[1].strip()            # без «Да-а-а-а!!»
            make(orig, en_text, rest, 42, base + ' — A без клича.wav')
            make(orig, en_text, 'Да! ' + rest, 42, base + ' — B клич коротко.wav')
            make(orig, en_text, text, 7, base + ' — C как в переводе, дубль 7.wav')
            make(orig, en_text, text, 123, base + ' — D как в переводе, дубль 123.wav')
        notes.append('')
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(notes))
    print('=== готово', flush=True)


if __name__ == '__main__':
    main()
