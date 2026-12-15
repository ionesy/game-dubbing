# -*- coding: utf-8 -*-
"""Скан детских голосов на «синтовость» (10.12.2026, Anatoly: мальчик nhm_child_citizen_2 звучит синтово, найти такие же).
DNSMOS (sig — естественность голоса, ovr — общее) по 30 русским репликам каждого детского голоса и по их английским
оригиналам; провал русского против оригинала = подозрение. Итог — дубляж-готово\\скан-детских.tsv."""
import csv, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'инструменты', 'dnsmos'))
import numpy as np, soundfile as sf
import dnsmos
from образцы_голосов import decode
import архив as A
ROOT = os.path.dirname(HERE); DONE = os.path.join(ROOT, 'дубляж-готово')
TMP = os.path.join(DONE, 'скан-детских'); os.makedirs(TMP, exist_ok=True)
rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t') if 'child' in r['голос']]
files, _ = A.read_pamt('0006')
by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
voices = sorted({r['голос'] for r in rows})
out = ['голос\tреплик\tsig_ru\tovr_ru\tsig_en\tovr_en\tразница_sig']
rnd = random.Random(7)
for v in voices:
    cand = [r for r in rows if r['голос'] == v and len(r['текст']) > 25 and os.path.exists(os.path.join(DONE, v, r['ключ'] + '.ogg'))]
    take = rnd.sample(cand, min(30, len(cand)))
    ru, en = [], []
    for r in take:
        s = dnsmos.score(os.path.join(DONE, v, r['ключ'] + '.ogg')); ru.append(s)
        e = by_stem.get((v + '_' + r['ключ']).lower())
        if e:
            w = os.path.join(TMP, 'en.wav'); decode(e, w); en.append(dnsmos.score(w))
    f = lambda xs, k: float(np.median([x[k] for x in xs])) if xs else 0
    keys = list(ru[0].keys()) if isinstance(ru[0], dict) else None
    sr_, or_ = (f(ru, 'sig'), f(ru, 'ovr')) if keys else (np.median([x[0] for x in ru]), np.median([x[2] for x in ru]))
    se, oe = (f(en, 'sig'), f(en, 'ovr')) if keys else (np.median([x[0] for x in en]), np.median([x[2] for x in en]))
    out.append('%s\t%d\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f' % (v, len(take), sr_, or_, se, oe, sr_ - se))
    print(out[-1], flush=True)
open(os.path.join(DONE, 'скан-детских.tsv'), 'w', encoding='utf-8').write('\n'.join(out))
