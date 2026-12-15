# -*- coding: utf-8 -*-
"""Женский Клифф/Оонгка: междометия («Хм», «А?», «Уф»), которые генератор не озвучивает, — живые звуки
Дамиан из файлов игры (10.12.2026). Пара — по смыслу (группа) и длине. Пишет в дубляж-женский и прослушку."""
import csv, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import soundfile as sf
from образцы_голосов import decode
from проба_правок import Pack
ROOT = os.path.dirname(HERE)
FEM = os.path.join(ROOT, 'дубляж-женский')
SCAN = os.path.join(FEM, 'междометия-скан')
OUT = os.path.join(ROOT, 'Примеры', 'Прослушка 10.12', 'Женские междометия')
D = 'unique_damian'
# Звуки Дамиан по группам: (пакет 0 игра / 1 DLC, ключ). Группы — по английскому тексту и распознаванию.
POOL = {
    'хм': [(0, 'aidialogstringinfo_waiting_43557'), (0, 'aidialogstringinfogroup_minigame_idle_39743'),
           (0, 'aidialogstringinfogroup_dev_39283'), (0, 'aidialogstringinfogroup_dev_39097'),
           (1, 'greymanecamp_3900_dlc_player_00063'), (1, 'damianstory_0600_dlc_player_00120'),
           (0, 'node_her_glenbrightmanor_grace_0500_player_00026')],
    'хм!': [(0, 'cd_minigame_duel_spear_player_00037'), (0, 'bloodcoronation_3350_dlc_player_00047')],
    'вопрос': [(1, 'damianstory_0100_dlc_player_00029'), (1, 'damianstory_1300_dlc_player_00010'),
               (1, 'damianstory_1500_dlc_player_01036'), (0, 'faction_seniavillage_1900_player_00002')],
    'ха': [(0, 'node_crim_tashkalp_1800_player_00021'), (0, 'node_del_redfoxtradepost_questioning_0900_player_00010')],
    'ох': [(1, 'damianstory_0220_dlc_player_00069'), (1, 'damianstory_1300_dlc_player_00004'),
           (1, 'damianstory_0600_dlc_player_00140')],
    'фух': [(1, 'damianstory_0700_dlc_player_00195'), (1, 'damianstory_1500_dlc_player_00062'),
            (1, 'damianstory_1500_dlc_player_00636')],
    'усилие': [(0, 'fullplatearmortroll_0110_player_00006'), (0, 'node_calphadecastle_misappropriation_1800_player_00009'),
               (1, 'armor_goblin_9000_dlc_player_00134'), (0, 'bloodthrone_0100_dlc_npc_00_00166'),
               (1, 'damianstory_0600_dlc_player_00117')],
    'крик': [(1, 'damianstory_9010_dlc_player_00111')],
}
# Прямые пары: та же реплика у Дамиан (общие реплики героя — объятия, бой с троллем).
DIRECT = {'aidialogstringinfo_hug_54138': (1, 'aidialogstringinfo_hug_54146'),
          'aidialogstringinfo_hug_54142': (1, 'aidialogstringinfo_hug_54146'),
          'aidialogstringinfo_hug_54140': (1, 'aidialogstringinfo_hug_54148'),
          'aidialogstringinfo_hug_54144': (1, 'aidialogstringinfo_hug_54148'),
          'fullplatearmortroll_0110_player_00007': (0, 'fullplatearmortroll_0110_player_00007')}
GROUP = {'aidialogstringinfo_battleing_44870': 'ха', 'questdialog_contents_07346': 'усилие',
         'questdialog_contents_07351': 'фух', 'bloodthrone_0300_dlc_npc_00_00003': 'фух',
         'oongkastory_1320_dlc_player_00196': 'крик', 'oongkastory_1310_dlc_player_00096': 'вопрос'}


def group(key, en):
    if key in GROUP: return GROUP[key]
    e = en.lower()
    if '?' in e: return 'вопрос'
    if re.search(r'u+r+g+h|ugh|agh|argh', e): return 'усилие'
    if re.search(r'^oh', e): return 'ох'
    if re.search(r'hmph|hm+!', e): return 'хм!'
    return 'хм'


def dur(p):
    i = sf.info(p); return i.frames / i.samplerate


def main():
    os.makedirs(OUT, exist_ok=True)
    packs = {0: Pack(False), 1: Pack(True)}
    src = {}
    def damian(pk, key):
        p = os.path.join(SCAN, '%d_%s.wav' % (pk, key))
        if not os.path.exists(p):
            decode(packs[pk].by_stem[(D + '_' + key).lower()], p)
        return p
    used = {}
    rep = ['Женский Клифф и Оонгка — междометия голосом Дамиан (живые звуки из игры), 10.12.2026.',
           'У каждой: 1 оригинал (мужской, английский — в игре сейчас звучит он), 2 женский (Дамиан).', '']
    tsv = []
    n = 0
    for dlc in (0, 1):
        pk = packs[dlc]
        for r in pk.rows:
            v, key = r['голос'], r['ключ']
            if v not in ('unique_kliff', 'unique_oongka'): continue
            dst = os.path.join(FEM, v, key + '.ogg')
            if os.path.exists(dst): continue
            n += 1
            who = 'Клифф' if v == 'unique_kliff' else 'Оонгка'
            en = pk.en.get(key, ('', ''))[1]
            base = os.path.join(OUT, '%02d %s' % (n, who))
            decode(pk.by_stem[(v + '_' + key).lower()], base + ' — 1 оригинал.wav')
            d0 = dur(base + ' — 1 оригинал.wav')
            if key in DIRECT:
                g, (sp, sk) = 'та же реплика', DIRECT[key]
            else:
                g = group(key, en)
                cands = [(abs(dur(damian(p, k)) - d0) + 0.25 * used.get(k, 0), p, k) for p, k in POOL[g]]
                _, sp, sk = min(cands)
            used[sk] = used.get(sk, 0) + 1
            a, sr = sf.read(damian(sp, sk), dtype='float32')
            sf.write(dst, a, sr, format='OGG', subtype='VORBIS')
            shutil.copyfile(dst, base + ' — 2 женский.ogg')
            tsv.append('\t'.join([v, key, r['текст'], en, g, '%d_%s' % (sp, sk)]))
            rep.append('%02d %s%s: «%s» (%s) → Дамиан, группа «%s»' % (n, who, ' DLC' if dlc else '', r['текст'], en, g))
    open(os.path.join(FEM, 'междометия.tsv'), 'w', encoding='utf-8').write('\n'.join(tsv))
    open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
    print('подставлено', n)


if __name__ == '__main__':
    main()
