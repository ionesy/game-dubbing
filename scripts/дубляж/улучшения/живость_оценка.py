"""Живость, проверка на «металл» (03.12.2026): DNSMOS (инструменты\dnsmos) для всех замен из живость-переделка.tsv —
стало (текущий .ogg), было (Корзина\дубляж-улучшения\живость\), оригинал. → дубляж-готово\живость-оценка.tsv.
Калибровка на прослушке 20 (Anatoly: металл — 4 и 9): у них стало sig 2.74 и 2.44, у остальных ≥ 2.97 (кроме 12 —
у оригинала самого 1.28, эффект)."""
import csv
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'инструменты', 'dnsmos'))
import общее as O       # noqa: E402
import dnsmos as M      # noqa: E402

LOG = os.path.join(O.DONE, 'живость-переделка.tsv')
OUT = os.path.join(O.DONE, 'живость-оценка.tsv')

st = {}
for l in open(LOG, encoding='utf-8'):
    p = l.rstrip('\n').split('\t')
    if len(p) >= 3:
        st[(p[0], p[1])] = p[2]
rep = [vk for vk, s in st.items() if s == 'заменено']
packs = {(r['голос'], r['ключ']): pack for pack, r in O.rows_all()}
t = os.path.join(tempfile.gettempdir(), 'cd_dnsmos.wav')
out = open(OUT, 'w', encoding='utf-8', newline='')
out.write('голос\tключ\tстало_sig\tстало_ovr\tбыло_sig\tбыло_ovr\tориг_sig\tориг_ovr\n')
for i, (v, k) in enumerate(rep, 1):
    s = M.score(O.ogg_path(v, k))
    b = M.score(os.path.join(O.BIN, 'живость', v + '__' + k + '.ogg'))
    o = M.score(O.decode(O.wem_path(packs[(v, k)], v, k), t))
    out.write('%s\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\n' % (v, k, s['sig'], s['ovr'], b['sig'], b['ovr'], o['sig'], o['ovr']))
    if i % 50 == 0:
        print(i, len(rep), flush=True)
out.close()
print('готово', len(rep))
