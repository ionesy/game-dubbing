# -*- coding: utf-8 -*-
"""Реплики, у которых в игре несколько голосов, а озвучен один (20.11.2026).

Пример: gimmick_sleep_bed_right_player_00001 («I can't sleep right now») есть
у unique_kliff, unique_damian и unique_oongka, а в реплики.tsv — только у Дамиана.
Ищем все .wem вида <голос>_<ключ>.wem, где ключ есть в реплики.tsv, а пары
(голос, ключ) нет. Без --записать — только счёт; с --записать — дописывает
недостающие строки в реплики.tsv (текст тот же), генератор их озвучит.
"""
import collections
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A   # noqa: E402

path = os.path.join(HERE, A.LINES)
rows = list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'))
fields = list(rows[0].keys())
have = {(r['голос'], r['ключ']) for r in rows}
by_key = {}
for r in rows:
    by_key.setdefault(r['ключ'].lower(), r)
files, _ = A.read_pamt(A.VOICE)
missing = []
for f in files:
    p = f['path']
    if not p.endswith('.wem') or 'english' not in p:
        continue
    stem = p.split('/')[-1][:-4]
    # голос_ключ: ключ — самый длинный хвост, который есть в реплики.tsv
    parts = stem.split('_')
    for i in range(1, len(parts)):
        key = '_'.join(parts[i:]).lower()
        if key in by_key:
            voice = '_'.join(parts[:i])
            r = by_key[key]
            if (voice, r['ключ']) not in have and voice != r['голос']:
                missing.append((voice, r))
            break
cnt = collections.Counter(v for v, _ in missing)
print('недостающих пар голос+реплика: %d' % len(missing))
for v, n in cnt.most_common(25):
    print('  %-30s %d' % (v, n))
if '--записать' in sys.argv:
    voices = {r['голос']: r.get('пол', '') for r in rows}
    with open(path, 'a', encoding='utf-8', newline='') as out:
        w = csv.DictWriter(out, fieldnames=fields, delimiter='\t')
        for v, r in missing:
            nr = dict(r)
            nr['голос'] = v
            if 'пол' in nr and v in voices:
                nr['пол'] = voices[v]
            w.writerow(nr)
    print('дописано в реплики.tsv: %d' % len(missing))
