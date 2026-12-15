# -*- coding: utf-8 -*-
"""Пакет озвучки для Definitive Mod Manager (DMM), 08.12.2026.

DMM — главный менеджер модов игры (Nexus crimsondesert/mods/633). Мод = zip:
  Russian Voice-Over (AI)\\manifest.json   (format crimson_browser_mod_v1, files_dir: files)
  Russian Voice-Over (AI)\\files\\0006\\sound\\windows\\english(us)\\<имя>.wem
DMM сам находит файл в игре по пути и подаёт его игре (с 2.04 файлы игры не трогает).
Реплики DLC кладём туда же, в 0006: пути у игры и DLC не пересекаются, а DMM ищет по имени
(не проверено на игре — проверить, слышен ли русский в DLC).

Размер слота в DMM не важен, поэтому всё — Vorbis High без ускорения:
  — реплики, что в установщике уже High (48 или 24 кГц: у модели звук до 12 кГц, 24 кГц без
    потерь), берём из установщик\\data (data-*.bin);
  — ужатые под слот (Medium, Low, ускоренные) и не влезшие — перекодируем в High 48.
Крики/стоны с «-» в текст-правки.tsv не кладём — остаётся английский оригинал.

Запуск: python в_dmm.py  → DMM\\Russian Voice-Over (AI) - DMM.zip
"""
import csv
import json
import os
import shutil
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import архив as A          # noqa: E402
import в_игру as V         # noqa: E402

DATA = os.path.join(ROOT, 'установщик', 'data')
DONE = os.path.join(ROOT, 'дубляж-готово')
REPORT = os.path.join(DONE, 'установка.tsv')
OUT = os.path.join(ROOT, 'DMM')
MOD = 'Russian Voice-Over (AI)'
VERSION = '1.3'   # 15.12.2026: высота голосов, зажёванный текст, ударения «берег», титан, правки перевода
# 1.2 — 10.12.2026: патч игры + ё, опечатки, ударения, мальчик
ZIP = os.path.join(OUT, MOD + ' - DMM.zip')
HQ = 'Vorbis Quality High'


def say(t):
    print(time.strftime('%d.%m %H:%M:%S '), t, flush=True)


def progress(pct, detail, eta=''):
    """Строка для шкалы — её разбирает jobs/dmm.ps1."""
    print('ШКАЛА %.1f|%s|%s' % (pct, detail, eta), flush=True)


def last_quality():
    """имя → качество последней установки (08.12), '' — не влезло."""
    q = {}
    for r in csv.reader(open(REPORT, encoding='utf-8'), delimiter='\t'):
        if r and r[0].startswith('08.12'):
            q[r[1].lower()] = '' if r[6] == 'не влезло' else (r[5] if r[6] == '1.00' else r[5] + ' уск')
    return q


def collect(dlc, q):
    """[(имя, ogg, entry, (data_off, len) | None)] — что класть в пакет из игры или DLC."""
    voice = 'dlc/dlc_01/0006' if dlc else '0006'
    lines = 'реплики-dlc.tsv' if dlc else 'реплики.tsv'
    tag = 'dlc' if dlc else 'game'
    files, _ = A.read_pamt(voice)
    wem = [f for f in files if f['path'].endswith('.wem')]
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in wem}
    by_pos = {(os.path.relpath(f['paz'], A.GAME).lower(), f['offset']): f for f in wem}
    have = {}
    for r in csv.DictReader(open(os.path.join(DATA, 'manifest-%s.tsv' % tag), encoding='utf-8'), delimiter='\t'):
        e = by_pos.get((r['paz'].lower(), int(r['offset'])))
        if e:
            have[e['path'].split('/')[-1][:-4].lower()] = (int(r['data_offset']), int(r['data_length']))
    out = []
    for r in csv.DictReader(open(os.path.join(HERE, lines), encoding='utf-8'), delimiter='\t'):
        if not r['голос']:
            continue
        name = (r['голос'] + '_' + r['ключ']).lower()
        ogg = os.path.join(DONE, r['голос'], r['ключ'] + '.ogg')
        e = by_stem.get(name)
        if not e or e['comp'] != e['orig'] or not os.path.exists(ogg):
            continue
        out.append((name, ogg, e, have.get(name) if q.get(name) in ('High 48', 'High 24') else None, tag))
    return out


def reconvert(part, k):
    """Порция → {имя: байты .wem High 48}."""
    wavdir = os.path.join(V.WORK, 'dmm-wav%d' % k)
    os.makedirs(wavdir, exist_ok=True)
    items = []
    for name, ogg, e, _, _ in part:
        w = os.path.join(wavdir, name + '.wav')
        V.to_wav_fast(ogg, w, 48000)
        items.append((name, w, HQ))
    got = V.convert(items, 'dmm%d' % k)
    shutil.rmtree(wavdir, ignore_errors=True)
    return got


def write(dest_root, e, b):
    p = os.path.join(dest_root, *e['path'].split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(b)


def main():
    t0 = time.time()
    q = last_quality()
    items = collect(False, q) + collect(True, q)
    reuse = [x for x in items if x[3]]
    todo = [x for x in items if not x[3]]
    say('в пакет: %d (игра %d, DLC %d); из установщика как есть: %d, перекодировать в High 48: %d' % (
        len(items), sum(1 for x in items if x[4] == 'game'), sum(1 for x in items if x[4] == 'dlc'),
        len(reuse), len(todo)))
    moddir = os.path.join(OUT, MOD)
    if os.path.exists(moddir):
        shutil.rmtree(moddir)
    files_root = os.path.join(moddir, 'files', '0006')
    os.makedirs(files_root)

    # 1) готовые High 48 из установщика
    bins = {t: open(os.path.join(DATA, 'data-%s.bin' % t), 'rb') for t in ('game', 'dlc')}
    for i, (name, ogg, e, (off, ln), tag) in enumerate(reuse):
        bins[tag].seek(off)
        write(files_root, e, bins[tag].read(ln))
        if i % 5000 == 0:
            progress(10.0 * i / len(reuse), 'готовые реплики: %d из %d' % (i, len(reuse)))
    for f in bins.values():
        f.close()
    say('готовые записаны: %d' % len(reuse))

    # 2) перекодировка ужатых и не влезших
    bad = []
    parts = [todo[i:i + V.BATCH] for i in range(0, len(todo), V.BATCH)]
    done = 0
    t1 = time.time()
    with ThreadPoolExecutor(V.WORKERS) as pool:
        futs = {pool.submit(reconvert, part, k): part for k, part in enumerate(parts)}
        for fut in as_completed(futs):
            part = futs[fut]
            got = fut.result()
            for name, ogg, e, _, _ in part:
                b = got.get(name)
                if b:
                    write(files_root, e, b)
                else:
                    bad.append(name)
            done += len(part)
            sp = (time.time() - t1) / done
            left = (len(todo) - done) * sp / 60
            say('перекодировано %d / %d, осталось ~%.0f мин' % (done, len(todo), left))
            progress(10 + 75.0 * done / len(todo), 'перекодировано %d из %d' % (done, len(todo)),
                     '~%.0f мин' % left)
    if bad:
        say('не перекодировались (%d): %s' % (len(bad), ', '.join(bad[:20])))

    # 3) описание мода для DMM + readme
    with open(os.path.join(moddir, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({
            'format': 'crimson_browser_mod_v1',
            'id': 'RussianVoiceOverAI',
            'title': MOD,
            'author': 'ionesy',
            'version': VERSION,
            'description': 'Unofficial Russian AI voice-over for Crimson Desert and the Charting the Unknown DLC '
                           '(about 72,000 lines), based on the official Russian translation. Replaces the English '
                           'voice: set the game voice language to English and the text language to Russian. Free.',
            'enabled': True,
            'priority': 1,
            'files_dir': 'files',
        }, f, ensure_ascii=False, indent=2)
        f.write('\n')
    shutil.copy(os.path.join(HERE, 'dmm-readme.txt'), os.path.join(moddir, 'README.txt'))

    # 4) zip: .wem уже сжаты — без сжатия; сначала .part, проверка, потом на место
    progress(86, 'архив')
    all_files = []
    for d, _, fs in os.walk(moddir):
        for fn in fs:
            all_files.append(os.path.join(d, fn))
    part_p = ZIP + '.part'
    with zipfile.ZipFile(part_p, 'w', allowZip64=True) as z:
        for i, p in enumerate(sorted(all_files)):
            arc = os.path.relpath(p, OUT).replace('\\', '/')
            ct = zipfile.ZIP_STORED if p.endswith('.wem') else zipfile.ZIP_DEFLATED
            z.write(p, arc, compress_type=ct)
            if i % 5000 == 0:
                progress(86 + 10.0 * i / len(all_files), 'архив: %d из %d файлов' % (i, len(all_files)))
    progress(96, 'проверка архива')
    with zipfile.ZipFile(part_p) as z:
        badz = z.testzip()
        n = len(z.namelist())
    if badz:
        sys.exit('архив битый: ' + badz)
    os.replace(part_p, ZIP)
    wems = sum(1 for p in all_files if p.endswith('.wem'))
    say('ГОТОВО: %s — %.2f ГБ, файлов %d (.wem %d), не перекодировались %d, %.0f мин' % (
        ZIP, os.path.getsize(ZIP) / 2**30, n, wems, len(bad), (time.time() - t0) / 60))
    progress(100, 'готово: %d реплик, %.2f ГБ' % (wems, os.path.getsize(ZIP) / 2**30))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
