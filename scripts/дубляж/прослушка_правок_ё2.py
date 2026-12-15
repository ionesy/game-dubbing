# -*- coding: utf-8 -*-
"""Прослушка второго круга правок (10.12.2026): опечатки перевода и «ё» из скан_ошибок.py — было / стало."""
import csv, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import генератор as G
BIN = r'D:\Claude\Корзина\дубляж-ё'
OUT = os.path.join(G.ROOT, 'Примеры', 'Прослушка 10.12', 'Буква ё и опечатки — круг 2')
os.makedirs(OUT, exist_ok=True)
rows = {}
for tsv in ('реплики.tsv', 'реплики-dlc.tsv'):
    for r in csv.DictReader(open(os.path.join(HERE, tsv), encoding='utf-8'), delimiter='\t'):
        rows[(r['голос'], r['ключ'])] = r
fem = G.female_voices(); rep = ['Опечатки перевода и «ё» — круг 2 (10.12.2026): 1 было, 2 стало.', '']
items = []
for f in sorted(os.listdir(BIN)):
    for tag in ('.до-правки-текста.ogg', '.ё-2.ogg', '.с-ё-отклонён.ogg'):
        if f.endswith(tag):
            v, k = f[:-len(tag)].split('__')
            if tag == '.с-ё-отклонён.ogg':
                continue
            if k in ('questdialog_contents_03532', 'questdialog_contents_06855'):
                pass
            items.append((v, k, f))
for n, (v, k, f) in enumerate(items, 1):
    r = rows[(v, k)]
    shutil.copyfile(os.path.join(BIN, f), os.path.join(OUT, '%02d — 1 было.ogg' % n))
    shutil.copyfile(os.path.join(G.DONE, v, k + '.ogg'), os.path.join(OUT, '%02d — 2 стало.ogg' % n))
    new = G.ru_text(r, fem)
    rep.append('%02d  было: %s' % (n, G.clean_ru(r['текст'])))
    if new != G.clean_ru(r['текст']):
        rep.append('    стало: %s' % new)
open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
print(len(items))
