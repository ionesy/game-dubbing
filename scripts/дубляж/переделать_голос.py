# -*- coding: utf-8 -*-
"""Переделать голоса целиком с новым («спокойным») образцом.

Для голосов, где модель часто договаривает хвост английского образца.
Старый образец — в дубляж-образцы\\<голос>\\прежний\\, готовые .ogg голоса
удаляются, затем генератор озвучивает их заново.
Запуск: python дубляж\\переделать_голос.py <голос> [<голос> ...]
"""
import csv
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import архив as A                       # noqa: E402
from сопоставить import load_lines      # noqa: E402
from чистый_образец import build_ref    # noqa: E402

REFS = os.path.join(ROOT, 'дубляж-образцы')
DONE = os.path.join(ROOT, 'дубляж-готово')

calm = '--спокойный' in sys.argv
voices = [a for a in sys.argv[1:] if not a.startswith('--')]
rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
        if r['голос'] in voices]
en = load_lines('0020')
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
for v in voices:
    d = os.path.join(REFS, v)
    old = os.path.join(d, 'прежний')
    os.makedirs(old, exist_ok=True)
    for f in ('ref.wav', 'ref.txt'):
        if os.path.exists(os.path.join(d, f)):
            shutil.move(os.path.join(d, f), os.path.join(old, f))
    kind = build_ref(v, d, en, [r for r in rows if r['голос'] == v], by_stem, calm=calm)
    if not kind:
        for f in ('ref.wav', 'ref.txt'):
            shutil.copy(os.path.join(old, f), os.path.join(d, f))
        print(v, ': спокойного образца не собрать, оставлен прежний')
        continue
    n = 0
    for r in rows:
        p = os.path.join(DONE, v, r['ключ'] + '.ogg')
        if r['голос'] == v and os.path.exists(p):
            os.remove(p); n += 1
    print('%s: новый образец (%s): %s | удалено реплик на переделку: %d' %
          (v, kind, open(os.path.join(d, 'ref.txt'), encoding='utf-8').read()[:100], n), flush=True)
