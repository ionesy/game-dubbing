# -*- coding: utf-8 -*-
"""Копия всей английской озвучки игры в проект: оригинал-англ\\<пакет>\\<имя>.wem.

Зачем (25.11.2026): после установки дубляжа в 0006 лежит наш русский звук, и образцы
«из игры» оказались русскими. С копией архив игры для образцов больше не нужен:
архив.read_file сам берёт .wem отсюда (см. ORIG в архив.py).
Запускать только когда в игре оригинал (Steam → «Проверить целостность файлов»):
скрипт проверяет, что слоты заполнены целиком, иначе отказывается.
Только чтение файлов игры.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A   # noqa: E402

PACKS = {'игра': '0006', 'dlc': 'dlc/dlc_01/0006'}


def main():
    for name, folder in PACKS.items():
        files, _ = A.read_pamt(folder)
        wem = [f for f in files if f['path'].endswith('.wem')]
        out = os.path.join(A.ORIG, name)
        os.makedirs(out, exist_ok=True)
        stems = {}
        for f in wem:
            stems.setdefault(f['path'].split('/')[-1].lower(), []).append(f)
        dup = sum(1 for v in stems.values() if len(v) > 1)
        n = bad = 0
        handles = {}
        for stem, lst in stems.items():
            e = lst[0]
            h = handles.setdefault(e['paz'], open(e['paz'], 'rb'))
            h.seek(e['offset'])
            b = h.read(e['comp'])
            if b[:4] != b'RIFF' or int.from_bytes(b[4:8], 'little') + 8 != e['comp']:
                bad += 1            # хвост из нулей — это наш дубляж, не оригинал
                continue
            dst = os.path.join(out, stem)
            if not (os.path.exists(dst) and os.path.getsize(dst) == len(b)):
                with open(dst + '.part', 'wb') as w:
                    w.write(b)
                os.replace(dst + '.part', dst)
            n += 1
        for h in handles.values():
            h.close()
        print('%s: сохранено %d, не оригинал %d, повторяющихся имён %d' % (name, n, bad, dup), flush=True)
        if bad:
            sys.exit('В архиве %s не оригинал — проверь целостность файлов в Steam' % folder)


if __name__ == '__main__':
    main()
