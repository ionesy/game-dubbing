# -*- coding: utf-8 -*-
"""Проба по замечаниям Anatoly к «подозрительным голосам» (27.11.2026).

  04, 11, 20, 50  синтетические — мягче и женственнее: A тон опущен до оригинала,
                  B свой образец из самой низкой спокойной фразы, C чужой мягкий голос
                  (ведьма Бари; для мальчика 50 — голос из 36)
  23, 29, 44      детские — голос из 36 (донор, голоса-правки.tsv)
  37, 46          голос из 43 (донор)
  26, 52, 53, 54, 56  интонация / 54 не тот голос — новый подбор (общий образец только если
                  дубли по реплике заметно хуже)
  Дамиан          реплики в женском роде (род.py)
Папка голоса-клон\\сравнение\\правки голосов\\. В игру не пишет.
"""
import csv
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import numpy as np              # noqa: E402
import soundfile as sf          # noqa: E402
import подбор as S              # noqa: E402
from образцы_голосов import decode, wav_seconds   # noqa: E402
from образец_f5 import clean_en                   # noqa: E402
from сопоставить import load_lines                # noqa: E402
from род import fem                               # noqa: E402

SUS = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'подозрительные голоса')
OUT = os.path.join(G.ROOT, 'голоса-клон', 'сравнение', 'правки голосов')
SCAN = r'D:\Claude\Корзина\скан-голосов'
BARI = 'реплика:unique_witch_bari/questdialog_hello_02250'
KID = 'реплика:nhw_child_citizen_2/aidialogstringinfo_affinity_low_52037'
SOFT = {'04': BARI, '11': BARI, '20': BARI, '50': KID}
DONOR = {'23', '29', '44', '37', '46'}
AGAIN = {'26', '52', '53', '54', '56'}
DAMIAN = ['Я уладил парочку дел. Хочешь послушать?', 'Я видел, как ты ошиваешься под чужими окнами!',
          'Давно я такого не чувствовал.', 'Я даже размяться не успел.',
          'Хочешь услышать о грозном злодее, которого я когда-то встретил?']


class Pack:
    """Всё, что нужно генератору для одного пакета (игра / DLC)."""

    def __init__(self, dlc):
        import архив as A
        lines = 'реплики-dlc.tsv' if dlc else 'реплики.tsv'
        self.rows = [r for r in csv.DictReader(open(os.path.join(HERE, lines), encoding='utf-8'),
                                               delimiter='\t') if r['голос']]
        self.by_voice = {}
        for r in self.rows:
            self.by_voice.setdefault(r['голос'], []).append(r)
        self.en = load_lines('dlc/dlc_01/0020' if dlc else '0020')
        files, _ = A.read_pamt('dlc/dlc_01/0006' if dlc else '0006')
        self.by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}


def shift_to(src, dst, f_from, f_to):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af',
                    'rubberband=pitch=%.4f:formant=preserved' % (f_to / f_from), dst], check=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    sus = {}
    for line in open(os.path.join(SUS, 'тексты.txt'), encoding='utf-8').read().split('\n\n'):
        p = line.strip().split('\n')
        if p and p[0][:2].isdigit():
            num = p[0][:2]
            name = p[0].split('  [')[0]
            sus[num] = name
    scan = {}
    for pack in ('игра', 'dlc'):
        for r in csv.DictReader(open(os.path.join(SCAN, pack, 'скан.tsv'), encoding='utf-8'), delimiter='\t'):
            if r['взят']:
                scan.setdefault((pack, r['голос']), []).append(r)

    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    asr = P.Asr()
    report = []
    packs = {}

    def get(dlc):
        if dlc not in packs:
            packs[dlc] = Pack(dlc)
        return packs[dlc]

    def dub(pk, v, key, text, donor=None, own=None):
        rd = os.path.join(G.REFS, v)
        persona = (os.path.join(rd, 'ref.wav'), open(os.path.join(rd, 'ref.txt'), encoding='utf-8').read().strip())
        kit = G.Kit(v, pk.by_voice[v], pk.en, pk.by_stem)
        e = pk.by_stem.get((v + '_' + key).lower())
        stressed = G.fix_vse(text, acc.process_all(text))
        main = get(False)       # доноры — из основной игры
        d = G.donor_ref(donor, main.en, main.by_stem) if donor else None
        if own:                 # свой голос, но образец — другая его фраза
            d = (os.path.join(G.REFS, '_доноры', '%s_%s.wav' % (v, own)), clean_en(pk.en[own][1]))
        return G.dub_line(tts, asr, kit, persona, e, key, pk.en, text, stressed, d)

    for num in sorted(set(SOFT) | DONOR | AGAIN):
        name = sus[num]
        dlc = name.endswith('(DLC)')
        v = name.split(' ', 1)[1].replace(' (DLC)', '')
        pk = get(dlc)
        lines = scan[('dlc' if dlc else 'игра', v)]
        s = max(lines, key=lambda r: float(r['балл']))
        key = s['ключ']
        text = G.ru_text({'текст': s['текст'], 'голос': v, 'пол': s['пол']}, G.female_voices())
        base = os.path.join(OUT, name)
        shutil.copyfile(os.path.join(SUS, name + ' — 0 оригинал.wav'), base + ' — 0 оригинал.wav')
        shutil.copyfile(os.path.join(SUS, name + ' — 2 исправлено.ogg'), base + ' — 1 было.ogg')
        fo = S.f0_file(base + ' — 0 оригинал.wav')
        notes = []
        if num in SOFT:
            prev = base + ' — 1 было.ogg'
            shift_to(prev, base + ' — A тон опущен до оригинала.wav', S.f0_file(prev), fo)
            # B: свой образец — самая низкая спокойная фраза персонажа
            got = []
            for r in pk.by_voice[v]:
                t = clean_en(pk.en[r['ключ']][1]) if r['ключ'] in pk.en else ''
                e = pk.by_stem.get((v + '_' + r['ключ']).lower())
                if e and t.endswith('.') and 15 <= len(t) <= 80 and r['ключ'] != key:
                    p = os.path.join(G.REFS, '_доноры', '%s_%s.wav' % (v, r['ключ']))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    decode(e, p)
                    if 2 <= wav_seconds(p) <= 6:
                        got.append((S.f0_file(p) or 999, r['ключ']))
                    else:
                        os.remove(p)
                if len(got) >= 15:
                    break
            got.sort()
            wav, sr, why = dub(pk, v, key, text, None, own=got[0][1])
            sf.write(base + ' — B свой голос, самая низкая фраза.ogg', wav, sr, format='OGG', subtype='VORBIS')
            notes.append('B: %s' % why)
            wav, sr, why = dub(pk, v, key, text, SOFT[num])
            who = 'голос ведьмы Бари' if SOFT[num] == BARI else 'голос из 36'
            sf.write(base + ' — C %s.ogg' % who, wav, sr, format='OGG', subtype='VORBIS')
            notes.append('C: %s' % why)
        else:
            donor = None
            if num in DONOR:
                donor = G.load_overrides()[v]
            wav, sr, why = dub(pk, v, key, text, donor)
            tag = ('голос из 36' if 'child' in (donor or '') else 'голос из 43') if donor else 'исправлено'
            sf.write(base + ' — 2 %s.ogg' % tag, wav, sr, format='OGG', subtype='VORBIS')
            notes.append(why)
        report.append('%s\n  RU: %s\n  оригинал %.0f Гц\n  %s\n' % (name, text, fo, '\n  '.join(notes)))
        print(name, '|', notes[-1][:120], flush=True)

    # Дамиан: женский род
    pk = get(False)
    by_text = {}
    for r in pk.by_voice['unique_damian']:
        by_text.setdefault(r['текст'].strip(), r)
    for i, t in enumerate(DAMIAN):
        r = by_text.get(t)
        if not r:
            continue
        base = os.path.join(OUT, 'Дамиан %d' % (i + 1))
        e = pk.by_stem[('unique_damian_' + r['ключ']).lower()]
        decode(e, base + ' — 0 оригинал.wav')
        old = os.path.join(G.ROOT, 'дубляж-готово', 'unique_damian', r['ключ'] + '.ogg')
        if os.path.exists(old):
            shutil.copyfile(old, base + ' — 1 было (мужской род).ogg')
        text = G.ru_text(r, G.female_voices())
        wav, sr, why = dub(pk, 'unique_damian', r['ключ'], text)
        sf.write(base + ' — 2 женский род.ogg', wav, sr, format='OGG', subtype='VORBIS')
        report.append('Дамиан %d\n  было: %s\n  стало: %s\n  %s\n' % (i + 1, t, text, why))
        print('Дамиан', i + 1, '|', text, flush=True)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('Правки по твоим замечаниям (27.11.2026). Номера — как в «подозрительных голосах».\n'
                '04, 11, 20, 50: A тон опущен до оригинала, B свой голос по самой низкой спокойной фразе,\n'
                'C чужой мягкий голос. 23, 29, 44 — голос из 36; 37, 46 — голос из 43;\n'
                '26, 52, 53, 54, 56 — новый подбор (общий образец — только если остальное заметно хуже).\n'
                'Дамиан — реплики в женском роде.\n\n')
        f.write('\n'.join(report))
    print('=== готово', flush=True)


if __name__ == '__main__':
    main()
