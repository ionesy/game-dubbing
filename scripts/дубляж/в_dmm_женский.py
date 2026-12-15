# -*- coding: utf-8 -*-
"""Дополнение для DMM: Клифф и Оонгка женским голосом (10.12.2026).

Ставится поверх основного мода «Russian Voice-Over (AI)»: заменяет только реплики unique_kliff и
unique_oongka (игра + DLC) на женский голос (донор — Дамиан, выбор Anatoly по пробе 09.12).
Источник — дубляж-женский\\<голос>\\<ключ>.ogg (генератор с DUB_FEMALE_DONOR), всё в Vorbis High 48.
Какой мод DMM ставит главнее при совпадении файлов — не проверено: priority 2 против 1 у основного,
порядок проверить на игре.

Запуск: python в_dmm_женский.py  → DMM\\Russian Voice-Over (AI) - Female Kliff and Oongka - DMM.zip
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
from в_dmm import reconvert, write, say, progress, OUT   # noqa: E402

SRC = os.path.join(ROOT, 'дубляж-женский')
VOICES = ('unique_kliff', 'unique_oongka')
MOD = 'Russian Voice-Over (AI) - Female Kliff and Oongka'
VERSION = '1.1'   # 15.12.2026: + NPC обращаются к героине в женском роде («Серогривая», «ты пришла»)
NPC_DIR = os.path.join(SRC, 'к-героине')


def npc_pairs():
    """(голос, ключ) реплик NPC к героине: кандидаты.tsv скана к_героине.py без пропусков."""
    p = os.path.join(NPC_DIR, 'кандидаты.tsv')
    if not os.path.exists(p):
        return set()
    return {(r['голос'], r['ключ']) for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')
            if not r['кому'].startswith('пропуск')}


NPC = npc_pairs()
ZIP = os.path.join(OUT, MOD + ' - DMM.zip')


def collect(dlc):
    voice = 'dlc/dlc_01/0006' if dlc else '0006'
    lines = 'реплики-dlc.tsv' if dlc else 'реплики.tsv'
    files, _ = A.read_pamt(voice)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    out, missing, npc = [], 0, 0
    for r in csv.DictReader(open(os.path.join(HERE, lines), encoding='utf-8'), delimiter='\t'):
        if r['голос'] in VOICES:
            ogg = os.path.join(SRC, r['голос'], r['ключ'] + '.ogg')
        elif (r['голос'], r['ключ']) in NPC:
            ogg = os.path.join(NPC_DIR, 'звук', r['голос'], r['ключ'] + '.ogg')
        else:
            continue
        name = (r['голос'] + '_' + r['ключ']).lower()
        e = by_stem.get(name)
        if not e or e['comp'] != e['orig']:
            continue
        if not os.path.exists(ogg):
            missing += 1
            continue
        out.append((name, ogg, e, None, 'dlc' if dlc else 'game'))
        npc += r['голос'] not in VOICES
    say('%s: NPC к героине %d' % ('DLC' if dlc else 'игра', npc))
    return out, missing


def main():
    t0 = time.time()
    g, mg = collect(False)
    d, md = collect(True)
    items = g + d
    say('в пакет: %d (игра %d, DLC %d); нет готового файла: %d' % (len(items), len(g), len(d), mg + md))
    moddir = os.path.join(OUT, MOD)
    if os.path.exists(moddir):
        shutil.rmtree(moddir)
    files_root = os.path.join(moddir, 'files', '0006')
    os.makedirs(files_root)

    bad, done, t1 = [], 0, time.time()
    parts = [items[i:i + V.BATCH] for i in range(0, len(items), V.BATCH)]
    with ThreadPoolExecutor(V.WORKERS) as pool:
        futs = {pool.submit(reconvert, part, 100 + k): part for k, part in enumerate(parts)}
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
            left = (len(items) - done) * (time.time() - t1) / done / 60
            progress(90.0 * done / len(items), 'перекодировано %d из %d' % (done, len(items)), '~%.0f мин' % left)
    if bad:
        say('не перекодировались (%d): %s' % (len(bad), ', '.join(bad[:20])))

    # звуки усилий (прыжки, удары, урон, смерть…) — Дамиана вместо Клиффа и Оонгки (усилия_женские.py, 12.12.2026)
    eff = os.path.join(ROOT, 'дубляж-женский', 'усилия')
    n_eff = 0
    if os.path.isdir(eff):
        dst = os.path.join(moddir, 'files', '0004', 'sound', 'windows', 'media')
        os.makedirs(dst, exist_ok=True)
        for fn in os.listdir(eff):
            if fn.endswith('.wem'):
                shutil.copyfile(os.path.join(eff, fn), os.path.join(dst, fn))
                n_eff += 1
    say('звуков усилий: %d' % n_eff)

    with open(os.path.join(moddir, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({
            'format': 'crimson_browser_mod_v1',
            'id': 'RussianVoiceOverAI_FemaleKliffOongka',
            'title': MOD,
            'author': 'ionesy',
            'version': VERSION,
            'description': 'Add-on for Russian Voice-Over (AI): Kliff and Oongka speak with a female voice, '
                           'lines in feminine grammatical gender, female combat/jump/effort sounds (Damiane), NPCs address the heroine '
                           'in feminine gender ("Серогривая"). For female character model mods. '
                           'Requires the main Russian Voice-Over (AI) mod and must override it.',
            'enabled': True,
            'priority': 2,
            'files_dir': 'files',
        }, f, ensure_ascii=False, indent=2)
        f.write('\n')
    shutil.copy(os.path.join(HERE, 'dmm-readme-женский.txt'), os.path.join(moddir, 'README.txt'))

    progress(92, 'архив')
    all_files = [os.path.join(dd, fn) for dd, _, fs in os.walk(moddir) for fn in fs]
    part_p = ZIP + '.part'
    with zipfile.ZipFile(part_p, 'w', allowZip64=True) as z:
        for p in sorted(all_files):
            ct = zipfile.ZIP_STORED if p.endswith('.wem') else zipfile.ZIP_DEFLATED
            z.write(p, os.path.relpath(p, OUT).replace('\\', '/'), compress_type=ct)
    with zipfile.ZipFile(part_p) as z:
        badz = z.testzip()
        n = len(z.namelist())
    if badz:
        sys.exit('архив битый: ' + badz)
    os.replace(part_p, ZIP)
    wems = sum(1 for p in all_files if p.endswith('.wem'))
    say('ГОТОВО: %s — %.0f МБ, файлов %d (.wem %d), не перекодировались %d, %.0f мин' % (
        ZIP, os.path.getsize(ZIP) / 2**20, n, wems, len(bad), (time.time() - t0) / 60))
    progress(100, 'готово: %d реплик' % wems)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
