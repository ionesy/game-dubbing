# -*- coding: utf-8 -*-
"""Женский Клифф/Оонгка: прыжки, кряхтение, звуки боя — живые звуки Дамианы из игры (12.12.2026).

Просьба daolee на Nexus: «все звуки прыжков, кряхтений, звуки в бою — остались от мужской версии Клифа».
Банки усилий героев (банки_усилий.py): vce_effort_kliff / old_kliff / woongka и мини-игры vce_pc_kliff_event.
У каждого банка переключатель по действиям (atk_short_f, dmg_dead_p, veh_horse_acc_lv2…) — одни и те же
56 действий у Клиффа и у Дамианы (vce_effort_demian). Каждому звуку Клиффа — звук Дамианы того же действия
(по возрастанию длины: короткий к короткому), длина и громкость пика — как у звука Клиффа (так игра не
заметит подмены; так же делал автор Maeve). Кодирование — Wwise, Vorbis High.

  python усилия_женские.py [--проба]
→ дубляж-женский\\усилия\\<id>.wem + список.tsv; прослушка — Примеры\\Женские усилия\\.
Файлы для DMM: files\\0004\\sound\\windows\\media\\<id>.wem (в_dmm_женский.py)."""
import csv
import os
import shutil
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import архив as A          # noqa: E402
import банки_усилий as BU  # noqa: E402
import в_игру as V         # noqa: E402

OUT = os.path.join(ROOT, 'дубляж-женский', 'усилия')
LISTEN = os.path.join(ROOT, 'Примеры', 'Женские усилия')
VGM = os.path.join(ROOT, 'инструменты', 'vgmstream', 'vgmstream-cli.exe')
HQ = 'Vorbis Quality High'
BANKS = ['vce_effort_kliff', 'vce_effort_old_kliff', 'vce_effort_woongka']
# мини-игры (дуэль, армрестлинг): событие → действие Дамианы
EVENTS = {
    'sfx_vce_pc_macduff_soc_armwrestling_ing': 'atk_struggle',
    'sfx_vce_pc_macduff_atk_duel_atk_duel_charge_f': 'atk_charge_f',
    'sfx_vce_pc_macduff_atk_duel_short_ff': 'atk_short_ff',
    'sfx_vce_pc_macduff_atk_duel_1st_short1f': 'atk_short_f',
    'sfx_vce_pc_macduff_atk_duel_1st_short1p': 'atk_short_f',
    'sfx_vce_pc_macduff_atk_duel_1st_chargeshortf': 'atk_charge_f',
    'sfx_vce_pc_macduff_atk_duel_1st_long2f': 'atk_long_f',
    'sfx_vce_pc_macduff_soc_blow': 'atk_mid_f',
    'sfx_vce_pc_macduff_soc_armwrestling_start': 'atk_ready',
    'sfx_vce_pc_macduff_atk_duel_1st_mid2f': 'atk_mid_f',
    'sfx_vce_pc_macduff_dmg_p': 'dmg_p',
    'sfx_vce_pc_macduff_soc_armwrestling_deadpress': 'atk_struggle',
    'sfx_vce_pc_macduff_soc_armwrestling_win': 'soc_cheerup',
    'sfx_vce_pc_macduff_soc_armwrestling_lose': 'dmg_pain_p',
}


def bar(p, what, eta=''):
    print('ШКАЛА %.1f|%s|%s' % (p, what, eta), flush=True)


def event_sounds(names):
    """{действие Дамианы: [id источников]} для мини-игр Клиффа (событие → действие Wwise → контейнер → звуки)."""
    import struct
    data, _ = BU.bank('vce_pc_kliff_event')
    o = BU.objects(data)
    src = {oid: struct.unpack_from('<IBII', d, 0)[2] for oid, (t, d) in o.items() if t == 2}

    def refs(oid, types):
        d = o[oid][1]
        u = {struct.unpack_from('<I', d, i)[0] for i in range(0, len(d) - 3)}
        return [x for x in u if x in o and o[x][0] in types and x != oid]

    def leaves(oid, depth=0):
        if oid in src:
            return [src[oid]]
        if depth > 4:
            return []
        out = []
        for k in refs(oid, (2, 5)):
            out += leaves(k, depth + 1)
        return out

    res = {}
    for oid, (t, _) in o.items():
        if t == 4 and names.get(oid) in EVENTS:
            for act in refs(oid, (3,)):
                for tgt in refs(act, (2, 5)):
                    res.setdefault(EVENTS[names[oid]], []).extend(leaves(tgt))
    return res


def decode(entry, dst):
    tmp = dst + '.wem'
    open(tmp, 'wb').write(A.read_file(entry))
    subprocess.run([VGM, '-o', dst, tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(tmp)
    w, sr = sf.read(dst, dtype='float32', always_2d=True)
    return w, sr


def fit(dw, dsr, kw, ksr):
    """Звук Дамианы под звук Клиффа: частота и каналы как у Клиффа, та же длина (длиннее — обрезка с затуханием,
    короче — тишина в конце), пик — как у Клиффа."""
    from math import gcd
    from scipy.signal import resample_poly
    x = dw.mean(1)
    if dsr != ksr:
        g = gcd(dsr, ksr)
        x = resample_poly(x, ksr // g, dsr // g).astype('float32')
    n = len(kw)
    if len(x) > n:
        x = x[:n].copy()
        f = min(int(0.06 * ksr), n)
        x[-f:] *= np.linspace(1, 0, f)
    else:
        x = np.concatenate([x, np.zeros(n - len(x), 'float32')])
    pk, kp = float(np.abs(x).max()), float(np.abs(kw).max())
    if pk > 0:
        x *= min(kp, 0.97) / pk
    return np.repeat(x[:, None], kw.shape[1], axis=1)


def main():
    probe = '--проба' in sys.argv
    t0 = time.time()
    bar(1, 'разбор банков')
    names = BU._names()
    media = {int(x['path'].split('/')[-1][:-4]): x for x in A.read_pamt('0004')[0]
             if '/media/' in x['path'] and x['path'].endswith('.wem')}
    dem = {a: [s for s in dict.fromkeys(v) if s in media] for a, v in BU.by_action('vce_effort_demian', names).items()}
    plan = []      # (банк, действие, id Клиффа, id Дамианы)
    sources = [(b, BU.by_action(b, names)) for b in BANKS] + [('vce_pc_kliff_event', event_sounds(names))]
    tmp = os.path.join(V.WORK, 'usilia-wav')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    dur = {}

    def length(sid):
        if sid not in dur:
            w, sr = decode(media[sid], os.path.join(tmp, 'd%d.wav' % sid))
            dur[sid] = len(w) / sr
        return dur[sid]

    seen = set()
    for b, acts in sources:
        for a, sids in acts.items():
            pool = dem.get(a) or []
            ks = [s for s in dict.fromkeys(sids) if s in media and s not in seen]
            if not pool or not ks:
                continue
            ks.sort(key=length)
            ds = sorted(pool, key=length)
            for i, s in enumerate(ks):
                j = round(i * (len(ds) - 1) / max(len(ks) - 1, 1))
                plan.append((b, a, s, ds[j]))
                seen.add(s)
    if probe:       # по одному звуку на действие основного банка
        got, short = set(), []
        for p in plan:
            if p[0] == 'vce_effort_kliff' and p[1] not in got:
                got.add(p[1])
                short.append(p)
        plan = short
    print('звуков к замене: %d' % len(plan), flush=True)

    os.makedirs(OUT, exist_ok=True)
    items = []
    for i, (b, a, ks, ds) in enumerate(plan):
        kw, ksr = decode(media[ks], os.path.join(tmp, 'k%d.wav' % ks))
        dw, dsr = sf.read(os.path.join(tmp, 'd%d.wav' % ds), dtype='float32', always_2d=True)
        out = fit(dw, dsr, kw, ksr)
        p = os.path.join(tmp, 'n%d.wav' % ks)
        sf.write(p, out, ksr, subtype='PCM_16')
        items.append(('%d' % ks, p, HQ))
        if i % 20 == 0:
            bar(5 + 45.0 * i / len(plan), 'подготовка: %d из %d' % (i, len(plan)))
    done = {}
    parts = [items[i:i + V.BATCH] for i in range(0, len(items), V.BATCH)]
    for k, part in enumerate(parts):
        done.update(V.convert(part, 'usilia%d' % k))
        bar(50 + 45.0 * (k + 1) / len(parts), 'Wwise: %d из %d' % (len(done), len(items)))
    for name, data in done.items():
        open(os.path.join(OUT, name + '.wem'), 'wb').write(data)
    with open(os.path.join(OUT, 'список.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['банк', 'действие', 'id Клиффа', 'id Дамианы', 'закодирован'])
        for b, a, ks, ds in plan:
            w.writerow([b, a, ks, ds, 'да' if str(ks) in done else 'нет'])

    # прослушка: по одному звуку на действие основного банка — 0 Клифф, 1 стало
    shutil.rmtree(LISTEN, ignore_errors=True)
    os.makedirs(LISTEN)
    notes, got, n = [], set(), 0
    for b, a, ks, ds in plan:
        if b != 'vce_effort_kliff' or a in got or str(ks) not in done:
            continue
        got.add(a)
        n += 1
        shutil.copyfile(os.path.join(tmp, 'k%d.wav' % ks), os.path.join(LISTEN, '%02d — 0 Клифф.wav' % n))
        shutil.copyfile(os.path.join(tmp, 'n%d.wav' % ks), os.path.join(LISTEN, '%02d — 1 стало (Дамиана).wav' % n))
        notes.append('%02d. %s' % (n, a))
    open(os.path.join(LISTEN, 'список.txt'), 'w', encoding='utf-8').write(
        'Звуки усилий женского Клиффа: прыжки, удары, урон, смерть, плавание, лошадь, работа.\n'
        '0 — Клифф (мужской), 1 — Дамиана, подогнана под длину и громкость звука Клиффа.\n'
        'atk — удары, dmg — урон, dead — смерть, swim — плавание, horse — лошадь, work — работа, soc — эмоции.\n\n'
        + '\n'.join(notes) + '\n')
    shutil.rmtree(tmp, ignore_errors=True)
    bar(100, 'готово: %d звуков, %.0f мин' % (len(done), (time.time() - t0) / 60))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
