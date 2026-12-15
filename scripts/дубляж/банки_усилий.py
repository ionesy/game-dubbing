# -*- coding: utf-8 -*-
"""Банки голосовых усилий героев (прыжки, кряхтение, бой) — для женского Клиффа (12.12.2026, просьба daolee на Nexus).
Имена банков нашлись в sound\\bin__\\windows\\soundbanksinfo_english(us).pasound (группа 0004), номер банка =
FNV-1 32 от имени: vce_effort_kliff → 694511365.bnk, vce_effort_demian → 744741431.bnk (группа 0006).
Звуки внутри банка — объекты Sound (HIRC тип 2) со ссылкой на источник: встроенный (DIDX/DATA) или
поток <id>.wem рядом."""
import struct
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A     # noqa: E402


def fnv(s):
    h = 2166136261
    for b in s.lower().encode():
        h = (h * 16777619) & 0xffffffff
        h ^= b
    return h


def chunks(data):
    p, out = 0, {}
    while p + 8 <= len(data):
        tag, size = data[p:p + 4].decode('latin1'), struct.unpack_from('<I', data, p + 4)[0]
        out[tag] = data[p + 8:p + 8 + size]
        p += 8 + size
    return out


def sounds(data):
    """[(id объекта, id источника, тип потока, размер в памяти)] + {id встроенного: (смещение, размер)}."""
    c = chunks(data)
    didx = {}
    if 'DIDX' in c:
        d = c['DIDX']
        for i in range(0, len(d), 12):
            mid, off, size = struct.unpack_from('<III', d, i)
            didx[mid] = (off, size)
    res = []
    h = c.get('HIRC', b'')
    if h:
        n = struct.unpack_from('<I', h, 0)[0]
        p = 4
        for _ in range(n):
            t = h[p]
            size, oid = struct.unpack_from('<II', h, p + 1)
            if t == 2:
                plug, stype, sid, msize = struct.unpack_from('<IBII', h, p + 9)
                res.append((oid, sid, stype, msize))
            p += 5 + size
    return res, didx, c.get('DATA', b'')


def bank(name, group='0006'):
    files, _ = A.read_pamt(group)
    want = '%d.bnk' % fnv(name)
    f = [x for x in files if x['path'].endswith('/' + want)][0]
    return A.read_file(f), files


if __name__ == '__main__':
    for nm in sys.argv[1:]:
        data, files = bank(nm)
        res, didx, dat = sounds(data)
        names = {x['path'].split('/')[-1] for x in files}
        stream = sum(('%d.wem' % s) in names for _, s, _, _ in res)
        print(nm, 'звуков', len(res), 'встроенных', sum(s in didx for _, s, _, _ in res), 'потоком (файл рядом)', stream,
              'типы', sorted({t for _, _, t, _ in res}))


def _names():
    """Имена из перечня банков (soundbanksinfo) по FNV — названия действий в переключателе."""
    import re
    files, _ = A.read_pamt('0004')
    f = [x for x in files if x['path'] == 'sound/bin__/windows/soundbanksinfo_english(us).pasound'][0]
    info = A.read_file(f)
    names = {}
    for s in re.findall(rb'[A-Za-z0-9_]{2,}', info):
        s = s.decode()
        for cut in range(0, 4):
            if len(s) - cut >= 2:
                names.setdefault(fnv(s[:len(s) - cut]), s[:len(s) - cut])
    return names


def objects(data):
    h = chunks(data)['HIRC']
    n = struct.unpack_from('<I', h, 0)[0]
    p, out = 4, {}
    for _ in range(n):
        t = h[p]
        size, oid = struct.unpack_from('<II', h, p + 1)
        out[oid] = (t, h[p + 9:p + 5 + size])
        p += 5 + size
    return out


def by_action(name, names=None):
    """{действие: [id источников (= <id>.wem в 0004\\sound\\windows\\media)]} для банка усилий героя."""
    names = names or _names()
    data, _ = bank(name)
    o = objects(data)
    src = {oid: struct.unpack_from('<IBII', d, 0)[2] for oid, (t, d) in o.items() if t == 2}

    def leaves(oid, seen=()):
        if oid in src:
            return [src[oid]]
        t, d = o[oid]
        kids = []
        u = [struct.unpack_from('<I', d, i)[0] for i in range(0, len(d) - 3)]
        for i, x in enumerate(u):        # список детей: count + count id подряд (шаг 4 байта)
            if 1 <= x <= 64 and i + 4 * x < len(u) + 4:
                ids = [u[i + 4 * (j + 1)] for j in range(x) if i + 4 * (j + 1) < len(u)]
                if len(ids) == x and all(y in o and y not in seen and y != oid for y in ids):
                    kids = ids
                    break
        out = []
        for k in kids:
            out += leaves(k, seen + (oid,))
        return out

    sw = [oid for oid, (t, _) in o.items() if t == 6][0]
    d = o[sw][1]
    u = [struct.unpack_from('<I', d, i)[0] for i in range(0, len(d) - 3)]
    res = {}
    for i, x in enumerate(u):
        if x in names and i + 4 < len(u):
            n = u[i + 4]
            if 1 <= n <= 16:
                ids = [u[i + 4 * (j + 2)] for j in range(n) if i + 4 * (j + 2) < len(u)]
                if len(ids) == n and all(y in o for y in ids):
                    res.setdefault(names[x], [])
                    for y in ids:
                        res[names[x]] += leaves(y)
    return res
