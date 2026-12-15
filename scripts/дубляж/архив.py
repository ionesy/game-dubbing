# -*- coding: utf-8 -*-
"""Чтение архивов Crimson Desert (.pamt/.paz) и текстов (.paloc).

ТОЛЬКО ЧТЕНИЕ: файлы игры открываются на 'rb', ничего не пишется.
Формат восстановлен по исходникам сообщества (lazorr410, MrIkso, Ekey,
CDUMM, localization-builder, crimsonforge) — код их не запускаем,
это своя реализация. Разбор формата — план.md, раздел «Формат архивов».
"""
import os
import struct

import lz4.block
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

GAME = r'D:\Games\Steam\steamapps\common\Crimson Desert'
M = 0xFFFFFFFF

# Какой пакет дубляжа: основная игра или DLC (переменная DUB_PACK=dlc, 21.11.2026).
# У DLC свои архивы (dlc\dlc_01\0006 — английский голос, 0022 — русский текст) и свой
# список реплик; готовые .ogg лежат там же, в дубляж-готово\<голос>\ (ключи не пересекаются).
DLC = os.environ.get('DUB_PACK', '').lower() == 'dlc'
VOICE = 'dlc/dlc_01/0006' if DLC else '0006'
TEXT = 'dlc/dlc_01/0022' if DLC else '0022'
EN = 'dlc/dlc_01/0020' if DLC else '0020'     # английский текст — для образцов голоса
LINES = 'реплики-dlc.tsv' if DLC else 'реплики.tsv'

# Копия английской озвучки (сохранить_оригинал.py, 25.11.2026). После установки
# дубляжа в архиве игры русский звук — .wem голоса читаем только отсюда.
ORIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'оригинал-англ')


def _orig_copy(entry):
    paz = entry['paz'].replace('\\', '/').lower()
    if not paz.endswith('.paz') or '/0006/' not in paz:
        return None
    pack = 'dlc' if '/dlc/' in paz else 'игра'
    return os.path.join(ORIG, pack, entry['path'].split('/')[-1].lower())


def _rol(x, k):
    return ((x << k) | (x >> (32 - k))) & M


def hashlittle(d, iv):
    """Jenkins lookup3 hashlittle."""
    n = len(d)
    a = b = c = (0xDEADBEEF + n + iv) & M
    i = 0
    while n - i > 12:
        a = (a + int.from_bytes(d[i:i + 4], 'little')) & M
        b = (b + int.from_bytes(d[i + 4:i + 8], 'little')) & M
        c = (c + int.from_bytes(d[i + 8:i + 12], 'little')) & M
        a = (a - c) & M; a ^= _rol(c, 4); c = (c + b) & M
        b = (b - a) & M; b ^= _rol(a, 6); a = (a + c) & M
        c = (c - b) & M; c ^= _rol(b, 8); b = (b + a) & M
        a = (a - c) & M; a ^= _rol(c, 16); c = (c + b) & M
        b = (b - a) & M; b ^= _rol(a, 19); a = (a + c) & M
        c = (c - b) & M; c ^= _rol(b, 4); b = (b + a) & M
        i += 12
    r = d[i:]
    if not r:
        return c
    r = r + b'\0' * (12 - len(r))
    a = (a + int.from_bytes(r[0:4], 'little')) & M
    b = (b + int.from_bytes(r[4:8], 'little')) & M
    c = (c + int.from_bytes(r[8:12], 'little')) & M
    c ^= b; c = (c - _rol(b, 14)) & M
    a ^= c; a = (a - _rol(c, 11)) & M
    b ^= a; b = (b - _rol(a, 25)) & M
    c ^= b; c = (c - _rol(b, 16)) & M
    a ^= c; a = (a - _rol(c, 4)) & M
    b ^= a; b = (b - _rol(a, 14)) & M
    c ^= b; c = (c - _rol(b, 24)) & M
    return c


_DELTAS = [0, 0x0A0A0A0A, 0x0C0C0C0C, 0x06060606,
           0x0E0E0E0E, 0x0A0A0A0A, 0x06060606, 0x02020202]


def seed_of(path):
    return hashlittle(path.replace('\\', '/').split('/')[-1].lower().encode(), 0xC5EDE)


def decrypt(data, path):
    """ChaCha20, ключ и IV из хеша имени файла (без папки)."""
    s = seed_of(path)
    kb = s ^ 0x60616263
    key = b''.join(struct.pack('<I', kb ^ d) for d in _DELTAS)
    iv = struct.pack('<I', s) * 4      # счётчик = seed, nonce = seed×3
    dec = Cipher(algorithms.ChaCha20(key, iv), mode=None).decryptor()
    return dec.update(data) + dec.finalize()


def _tree(buf, compact):
    nodes, pos = {}, 0
    while pos < len(buf):
        st = pos
        if compact:
            d = 0
            for sh in range(0, 35, 7):
                v = buf[pos]; pos += 1
                d |= (v & 0x7F) << sh
                if not v & 0x80:
                    break
            par = st - d if d else M
        else:
            par = struct.unpack_from('<I', buf, pos)[0]; pos += 4
        n = buf[pos]; pos += 1
        nodes[st] = (par, buf[pos:pos + n].decode('utf-8', 'replace'))
        pos += n
    return nodes


def _path(nodes, ref):
    p = []
    while ref != M and ref in nodes and len(p) < 256:
        ref, nm = nodes[ref]
        p.append(nm)
    return ''.join(reversed(p))


def read_pamt(folder):
    """Список файлов пакета: path, offset, comp, orig, paz, ctype."""
    pamt = os.path.join(GAME, folder, '0.pamt')
    with open(pamt, 'rb') as f:
        data = f.read()
    u = lambda o: struct.unpack_from('<I', data, o)[0]
    n = u(4)
    o = 12 + 12 * n
    dsz = u(o); o += 4; dirb = data[o:o + dsz]; o += dsz
    nsz = u(o); o += 4; namb = data[o:o + nsz]; o += nsz
    compact = bool((dsz and dirb[0] == 0) or (not dsz and nsz and namb[0] == 0))
    dt, nt = _tree(dirb, compact), _tree(namb, compact)
    fc = u(o); o += 4
    fold = [struct.unpack_from('<4I', data, o + 16 * i) for i in range(fc)]; o += 16 * fc
    cnt = u(o); o += 4
    recs = [struct.unpack_from('<5I', data, o + 20 * i) for i in range(cnt)]; o += 20 * cnt
    ext = []
    if compact and o + 4 <= len(data):
        es = u(o)
        ext = data[o + 4:o + 4 + es].decode('utf-8', 'replace').split('\0')
    owner = {}
    for _, ref, first, c in fold:
        fp = _path(dt, ref).strip('/') if ref != M else ''
        for i in range(first, first + c):
            owner[i] = fp
    out = []
    for i, (nref, off, cs, osz, fl) in enumerate(recs):
        nm = _path(nt, nref)
        if compact:
            e = ext[fl >> 24] if (fl >> 24) < len(ext) else ''
            if e and not e.startswith('.') and not nm.endswith(e):
                e = '.' + e
            nm += e
        out.append(dict(path=(owner.get(i, '') + '/' + nm).lstrip('/'), offset=off,
                        comp=cs, orig=osz, paz=os.path.join(GAME, folder, '%d.paz' % (fl & 0xFFFF)),
                        ctype=(fl >> 16) & 0xF, flags=fl))
    return out, dict(compact=compact, tail=len(data) - o, folders=fc, files=cnt)


ENCRYPTED_EXT = ('.xml', '.paloc', '.css', '.html', '.js', '.thtml')


def read_file(entry):
    if entry['path'].lower().endswith('.wem'):
        c = _orig_copy(entry)
        if c and os.path.exists(c):
            with open(c, 'rb') as f:
                return f.read()
    with open(entry['paz'], 'rb') as f:
        f.seek(entry['offset'])
        raw = f.read(entry['comp'])
    if entry['path'].lower().endswith(ENCRYPTED_EXT):
        raw = decrypt(raw, entry['path'])
    if raw[:5] == b'paloc' and len(raw) >= 512:      # обёртка 2.03+ [?]
        raw = raw[512:]
    if entry['path'].lower().endswith('.paloc') and entry['comp'] == entry['orig']:
        # 2.04: .paloc внутри — LZ4-блок целиком, хотя в оглавлении
        # comp == orig и тип сжатия 0 (проверено 18.11.2026). Размер
        # распакованного нигде не записан — даём потолок 64 МБ.
        try:
            return lz4.block.decompress(raw, uncompressed_size=64 << 20)
        except lz4.block.LZ4BlockError:
            return raw
    if entry['comp'] != entry['orig']:
        if entry['ctype'] != 2:
            raise ValueError('сжатие типа %d не поддержано: %s' % (entry['ctype'], entry['path']))
        raw = lz4.block.decompress(raw, uncompressed_size=entry['orig'])
    return raw


def parse_paloc(raw):
    """[(tag, key, text)] — UTF-8, запись: u32 tag, u32 0, u32 klen, key, u32 vlen, text."""
    out, o, n = [], 0, len(raw)
    while o + 12 <= n:
        tag, res, kl = struct.unpack_from('<III', raw, o)
        if kl > 4096 or o + 12 + kl + 4 > n:
            break
        key = raw[o + 12:o + 12 + kl].decode('utf-8', 'replace')
        o2 = o + 12 + kl
        vl = struct.unpack_from('<I', raw, o2)[0]
        if o2 + 4 + vl > n:
            break
        val = raw[o2 + 4:o2 + 4 + vl].decode('utf-8', 'replace')
        out.append((tag, key, val))
        o = o2 + 4 + vl
    return out, n - o
