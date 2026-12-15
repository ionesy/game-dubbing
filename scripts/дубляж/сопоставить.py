# -*- coding: utf-8 -*-
"""Русские реплики ↔ голос английской озвучки (по именам .wem в пакете 0006).

Имя .wem = <голосовой префикс>_<ключ реплики>. Префикс: nhm/nhw — мужчина/
женщина (h — human, d — dwarf, g — giant, t — troll), unique_<имя> —
уникальный персонаж, пусто — сюжетная сцена (роль в ключе: player/npc/boss).
Пишет реплики.tsv: ключ, раздел, голос, пол, текст.
Только чтение файлов игры.
"""
import collections
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A  # noqa: E402

DIALOG = ('questdialog', 'aidialog', 'sequencer', 'stageclosedialog')


def load_lines(folder=A.TEXT):
    files, _ = A.read_pamt(folder)
    lines = {}
    for e in files:
        sect = e['path'].split('/')[-1][:-6].split('.')[0]     # у DLC: aidialog.dlc_01.paloc
        if sect not in DIALOG:
            continue
        rows, _ = A.parse_paloc(A.read_file(e))
        for _, k, v in rows:
            lines[k.lower()] = (sect, v)
    return lines


def voice_files(folder=A.VOICE):
    files, _ = A.read_pamt(folder)
    return [f['path'].split('/')[-1][:-4].lower() for f in files
            if f['path'].endswith('.wem') and '/sound/windows/' in '/' + f['path']]


def gender_of(prefix, key):
    p = prefix.split('_')[0] if prefix else ''
    if len(p) == 3 and p[0] == 'n' and p[2] in 'mw':
        return 'м' if p[2] == 'm' else 'ж'
    if '_player_' in key or key.startswith('player_'):
        return 'м'           # Клифф
    return '?'


def main():
    lines = load_lines()
    keys = set(lines)
    voice = {}
    for stem in voice_files():
        parts = stem.split('_')
        for i in range(len(parts)):
            k = '_'.join(parts[i:])
            if k in keys:
                voice.setdefault(k, '_'.join(parts[:i]))
                break
    out = os.path.join(HERE, A.LINES)
    if os.path.exists(out) and '--заново' not in sys.argv:
        sys.exit('%s уже есть (в нём дописанные пары голосов) — перезапись только с --заново' % out)
    stat = collections.Counter()
    genders = collections.Counter()
    with open(out, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['ключ', 'раздел', 'голос', 'пол', 'текст'])
        for k, (sect, text) in sorted(lines.items()):
            pref = voice.get(k)
            g = gender_of(pref or '', k) if pref is not None else '?'
            stat[(sect, pref is not None)] += 1
            if pref is not None:
                genders[g] += 1
            w.writerow([k, sect, pref if pref is not None else '', g, text])
    print('реплик всего', len(lines), '| с английской озвучкой', len(voice))
    for sect in DIALOG:
        y, n = stat[(sect, True)], stat[(sect, False)]
        print('  %-17s %6d из %6d озвучено в оригинале' % (sect, y, y + n))
    print('пол говорящего у озвученных:', dict(genders))
    pref = collections.Counter(v.split('_')[0] if v else '(сцена)' for v in voice.values())
    print('типы голосов:', pref.most_common(12))
    uniq = collections.Counter('_'.join(v.split('_')[:2]) for v in voice.values() if v.startswith('unique_'))
    print('уникальных персонажей:', len(uniq), uniq.most_common(15))
    print('файл:', out)


if __name__ == '__main__':
    main()
