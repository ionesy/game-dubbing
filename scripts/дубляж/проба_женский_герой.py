# -*- coding: utf-8 -*-
"""Проба: Клифф и Оонгка женским голосом (09.12.2026).

Комментарий на Nexus (chepalaha): «версию под женских персонажей Клиф и Унка» — игроки ставят моды,
делающие героев женщинами. Здесь 7 реплик Клиффа и 7 Оонгки, текст в женском роде (род.py),
три женских голоса-донора: A Дамиан, B Наира, C ведьма Бари. Рядом английский оригинал и нынешняя
мужская версия. Длина — по оригиналу, как в основном дубляже. В игру не пишет.
"""
import csv
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import генератор as G           # noqa: E402
import soundfile as sf          # noqa: E402
import подбор as S              # noqa: E402
from образцы_голосов import decode   # noqa: E402
from проба_правок import Pack         # noqa: E402
from род import fem                   # noqa: E402

OUT = os.path.join(G.ROOT, 'Примеры', 'Прослушка 09.12', 'Женский голос Клиффа и Оонгки')
STOP = os.path.join(G.ROOT, 'дубляж-готово', 'СТОП-женский')
LINES = [
    ('Клифф', 'unique_kliff', 'greymanecamp_2000_globalgametrack_00045'),
    ('Клифф', 'unique_kliff', 'splithorn_boss_0400_dlc_player_00173'),
    ('Клифф', 'unique_kliff', 'aidialogstringinfo_minigame_seotda_win_43301'),
    ('Клифф', 'unique_kliff', 'basecamp_greywolf_beforescout_group_0100_player_00003'),
    ('Клифф', 'unique_kliff', 'demeniss_south_0200_dlc_player_00146'),
    ('Клифф', 'unique_kliff', 'greywolf_camp_7300_player_00096'),
    ('Клифф', 'unique_kliff', 'caliburn_boss_3900_player_00050'),
    ('Оонгка', 'unique_oongka', 'questdialog_contents_06277'),
    ('Оонгка', 'unique_oongka', 'aidialogstringinfogroup_criminal_02721'),
    ('Оонгка', 'unique_oongka', 'silver_armor_boss_6800_dlc_npc_00_00107'),
    ('Оонгка', 'unique_oongka', 'faction_velluavillage_2600_player_00010'),
    ('Оонгка', 'unique_oongka', 'greymanecamp_2200_globalgametrack_00227'),
    ('Оонгка', 'unique_oongka', 'aidialogstringinfo_reaction_minigame_rockpapersci_43135'),
    ('Оонгка', 'unique_oongka', 'aidialogstringinfogroup_criminal_02771'),
]
DONORS = [('A Дамиан', 'голос:unique_damian'), ('B Наира', 'голос:unique_nairah'),
          ('C ведьма Бари', 'голос:unique_witch_bari')]


def bar(pct, detail, eta=''):
    print('ШКАЛА %.1f|%s|%s' % (pct, detail, eta), flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    S.too_high = lambda *a: 0.0     # женский голос у мужского героя «выше оригинала» — это и нужно
    bar(0, 'загружаю модели')
    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    asr = P.Asr()
    pk = Pack(False)
    rows = {(r['голос'], r['ключ']): r for r in pk.rows}
    donors = [(tag, G.donor_ref(spec, pk.en, pk.by_stem)) for tag, spec in DONORS]
    kits = {}
    report = ['Клифф и Оонгка женским голосом — проба 09.12.2026.',
              'У каждой реплики: 1 английский оригинал, 2 сейчас (мужской голос), '
              '3–5 женские голоса: A Дамиан, B Наира, C ведьма Бари.',
              'Текст переведён в женский род («я пришёл» → «я пришла»). Субтитры в игре останутся как есть.', '']
    total, done, t0 = len(LINES) * len(DONORS), 0, time.time()
    counts = {}
    for who, v, key in LINES:
        if os.path.exists(STOP):
            print('остановлено', flush=True)
            return
        counts[who] = counts.get(who, 0) + 1
        name = '%s %02d' % (who, counts[who])
        base = os.path.join(OUT, name)
        r = rows[(v, key)]
        e = pk.by_stem[(v + '_' + key).lower()]
        decode(e, base + ' — 1 английский оригинал.wav')
        old = os.path.join(G.ROOT, 'дубляж-готово', v, key + '.ogg')
        if os.path.exists(old):
            shutil.copyfile(old, base + ' — 2 сейчас (мужской).ogg')
        male = G.clean_ru(G.src_text(r))
        text = fem(male)
        stressed = G.fix_vse(text, acc.process_all(text), pk.en[key][1] if key in pk.en else '')
        if v not in kits:
            kits[v] = G.Kit(v, pk.by_voice[v], pk.en, pk.by_stem)
        rd = os.path.join(G.REFS, v)
        persona = (os.path.join(rd, 'ref.wav'), open(os.path.join(rd, 'ref.txt'), encoding='utf-8').read().strip())
        report.append(name)
        report.append('  EN: %s' % (pk.en[key][1] if key in pk.en else ''))
        report.append('  сейчас: %s' % male)
        if text != male:
            report.append('  женский: %s' % text)
        for n, (tag, d) in enumerate(donors):
            wav, sr, why = G.dub_line(tts, asr, kits[v], persona, e, key, pk.en, text, stressed, d)
            sf.write(base + ' — %d женский %s.ogg' % (n + 3, tag), wav, sr, format='OGG', subtype='VORBIS')
            done += 1
            left = (time.time() - t0) / done * (total - done) / 60
            bar(100.0 * done / total, '%s, %s' % (name, tag), '~%.0f мин' % left if left >= 1 else '')
            print('%s | %s | %s' % (name, tag, why[:150]), flush=True)
        report.append('')
    with open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    print('=== готово', flush=True)


if __name__ == '__main__':
    main()
