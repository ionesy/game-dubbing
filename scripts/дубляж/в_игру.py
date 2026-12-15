# -*- coding: utf-8 -*-
"""Ставит готовый дубляж в игру: пишет наши .wem прямо в архивы 0006\\N.paz.

Как SynthVoice: «на месте» — каждый файл кладётся в слот оригинала (смещение
и размер из 0.pamt), остаток слота — нулями. 0.pamt и meta\\0.papgt НЕ
трогаем (на 2.04 их правка ломает запуск). Времена файлов .paz сохраняем
(игра, по данным моддеров, смотрит CreationTime).
Откат — Steam → «Проверить целостность файлов».

Преобразование: .ogg → WAV 48 кГц моно → WwiseConsole (Wwise 2023.1.19,
версия игры — BKHD 150) → .wem «Vorbis Quality High/Medium/Low».
Берём лучшее качество, которое помещается в слот; не помещается и Low —
чуть ускоряем (до ×1,35); не помещается и так — оставляем английский.

Запуск: python дубляж\\в_игру.py [--голос unique_kliff ...] [--проба] (без записи в игру)
Отчёт: дубляж-готово\\установка.tsv
"""
import csv
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import архив as A          # noqa: E402

WWISE = r'C:\Audiokinetic\Wwise2023.1.19.8928\Authoring\x64\Release\bin\WwiseConsole.exe'
# Проект Wwise для перекодировки. Кириллица в пути Wwise не мешает (проверено 02.12.2026); раньше
# лежал в AppData\Local, откуда его не видел Wwise, запущенный из вкладки Terminal приложения.
WORK = os.path.join(ROOT, 'инструменты', 'wwise')
PROJECT = os.path.join(WORK, 'cdconv', 'cdconv.wproj')
DONE = os.path.join(ROOT, 'дубляж-готово')
REPORT = os.path.join(DONE, 'установка.tsv')
QUALITIES = ['Vorbis Quality High', 'Vorbis Quality Medium', 'Vorbis Quality Low']
MAX_SPEEDUP = 1.35
BATCH = 200
WORKERS = 4
GAME_EXE = 'crimsondesert.exe'


def game_running():
    import psutil
    return any((p.info['name'] or '').lower() == GAME_EXE for p in psutil.process_iter(['name']))


def to_wav(src, dst, tempo=1.0, rate=48000):
    af = ['-af', 'atempo=%.4f' % tempo] if tempo != 1.0 else []
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, *af, '-ar', str(rate), '-ac', '1',
                    '-c:a', 'pcm_s16le', dst], check=True)


def convert(items, tag):
    """items: [(имя, wav, качество)] → {имя: байты .wem}"""
    d = os.path.join(WORK, 'run-' + tag)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, 'out'))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<ExternalSourcesList SchemaVersion="1" Root="%s">' % WORK]
    for name, wav, q in items:
        lines.append('  <Source Path="%s" Conversion="%s" Destination="%s.wem"/>' %
                     (os.path.relpath(wav, WORK), q, name))
    lines.append('</ExternalSourcesList>')
    lst = os.path.join(d, 'list.wsources')
    open(lst, 'w', encoding='utf-8').write('\n'.join(lines))
    r = subprocess.run([WWISE, 'convert-external-source', PROJECT, '--platform', 'Windows',
                        '--source-file', lst, '--output', os.path.join(d, 'out')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = {}
    od = os.path.join(d, 'out', 'Windows')
    for name, _, _ in items:
        p = os.path.join(od, name + '.wem')
        if os.path.exists(p):
            out[name] = open(p, 'rb').read()
    if not out:
        raise RuntimeError('Wwise ничего не сделал:\n' + r.stdout[-2000:] + r.stderr[-1000:])
    shutil.rmtree(d, ignore_errors=True)
    return out


def to_wav_fast(src, dst, rate=48000):
    """ogg (24 кГц) → WAV моно 16 бит нужной частоты без отдельного ffmpeg."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    w, sr = sf.read(src, dtype='float32')
    if w.ndim > 1:
        w = w.mean(axis=1)
    if sr != rate:
        from math import gcd
        g = gcd(sr, rate)
        w = resample_poly(w, rate // g, sr // g)
    sf.write(dst, np.clip(w, -1, 1), rate, subtype='PCM_16')


# Ступени: сначала как оригинал (48 кГц), потом родные 24 кГц модели —
# файл меньше без потерь (выше 12 кГц у нас звука нет). Игра доигрывает
# реплики любой длины (проверено Anatoly на Клиффе 19.11.2026).
STEPS = [('Vorbis Quality High', 48000), ('Vorbis Quality Medium', 48000),
         ('Vorbis Quality High', 24000), ('Vorbis Quality Medium', 24000),
         ('Vorbis Quality Low', 24000)]


def process_part(part, k):
    """Порция реплик → [(имя, entry, байты|None, качество, темп)]."""
    wavdir = os.path.join(WORK, 'wav%d' % k)
    os.makedirs(wavdir, exist_ok=True)
    wavs = {}
    for name, ogg, e in part:
        for rate in (48000, 24000):
            w = os.path.join(wavdir, '%s_%d.wav' % (name, rate))
            to_wav_fast(ogg, w, rate)
            wavs[name, rate] = w
    pending = {name: e for name, _, e in part}
    chosen = {}
    last = {}
    for s, (q, rate) in enumerate(STEPS):
        if not pending:
            break
        got = convert([('%s__%d' % (n, s), wavs[n, rate], q) for n in pending], '%dq' % k)
        for n in list(pending):
            b = got.get('%s__%d' % (n, s))
            last[n] = b
            if b and len(b) <= pending[n]['comp']:
                chosen[n] = (b, '%s %d' % (q[15:], rate // 1000), 1.0)
                del pending[n]
    # не влезло и в самую низкую ступень — ускоряем, все разом одной порцией
    if pending:
        q, rate = STEPS[-1]
        fast = {}
        for n, e in pending.items():
            low = last.get(n)
            need = (len(low) / e['comp']) * 1.04 if low else MAX_SPEEDUP
            tempo = min(max(need, 1.02), MAX_SPEEDUP)
            w2 = os.path.join(wavdir, n + '_fast.wav')
            to_wav(wavs[n, rate], w2, tempo, rate)
            fast[n] = (w2, tempo)
        got = convert([(n, w2, q) for n, (w2, _) in fast.items()], '%ds' % k)
        for n, (w2, tempo) in fast.items():
            b = got.get(n)
            if b and len(b) <= pending[n]['comp']:
                chosen[n] = (b, '%s %d' % (q[15:], rate // 1000), tempo)
            os.remove(w2)
    out = []
    for name, _, e in part:
        b, q, tempo = chosen.get(name, (None, '', 0))
        out.append((name, e, b, q, tempo))
        for rate in (48000, 24000):
            os.remove(wavs[name, rate])
    return out


def main():
    args = sys.argv[1:]
    dry = '--проба' in args
    if '--24' in args:          # проверка в игре: всё только в 24 кГц
        STEPS[:] = [s for s in STEPS if s[1] == 24000]
    out_dir = args[args.index('--выгрузить') + 1] if '--выгрузить' in args else None
    voices = [a for a in args if not a.startswith('--') and a != out_dir]   # папка выгрузки — не голос
    if not dry and game_running():
        sys.exit('Игра запущена — закрой Crimson Desert и запусти снова.')
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')
            if r['голос'] and (not voices or r['голос'] in voices)]
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    jobs = []
    for r in rows:
        ogg = os.path.join(DONE, r['голос'], r['ключ'] + '.ogg')
        e = by_stem.get((r['голос'] + '_' + r['ключ']).lower())
        if os.path.exists(ogg) and e and e['comp'] == e['orig']:
            jobs.append((r['голос'] + '_' + r['ключ'], ogg, e))
    print('реплик к установке: %d%s' % (len(jobs), ' (проба, в игру не пишу)' if dry else ''), flush=True)
    wavdir = os.path.join(WORK, 'wav')
    os.makedirs(wavdir, exist_ok=True)
    results = []            # (имя, entry, байты|None, качество, темп)
    t0 = time.time()
    parts = [jobs[i:i + BATCH] for i in range(0, len(jobs), BATCH)]
    from concurrent.futures import ThreadPoolExecutor, as_completed
    # Wwise гоняем в WORKERS процессов сразу — каждый со своей порцией
    with ThreadPoolExecutor(WORKERS) as pool:
        futs = [pool.submit(process_part, part, k) for k, part in enumerate(parts)]
        for fut in as_completed(futs):
            results.extend(fut.result())
            n = len(results)
            sp = (time.time() - t0) / n
            print('  преобразовано %d / %d, %.2f с/шт, осталось ~%.0f мин' %
                  (n, len(jobs), sp, (len(jobs) - n) * sp / 60), flush=True)
            stage('Установка в игру', 'преобразовано %d из %d (%.0f%%), осталось ~%.0f мин%s' % (
                n, len(jobs), 100.0 * n / len(jobs), (len(jobs) - n) * sp / 60, ' — проба' if dry else ''))

    ok = [r for r in results if r[2] is not None]
    print('влезло: %d, не влезло (останутся английскими): %d' % (len(ok), len(results) - len(ok)))
    from collections import Counter
    print('качество:', Counter(r[3] for r in ok), '| ускорено:', sum(1 for r in ok if r[4] > 1))
    with open(REPORT, 'a', encoding='utf-8', newline='') as f:
        wr = csv.writer(f, delimiter='\t')
        for name, e, b, q, tempo in results:
            wr.writerow([time.strftime('%d.%m %H:%M'), name, e['paz'][-5:], e['comp'], len(b) if b else '',
                         q, '%.2f' % tempo if b else 'не влезло'])
    if '--выгрузить' in args:
        export(ok, args[args.index('--выгрузить') + 1])
        if '--и-в-игру' not in args:     # и выгрузка, и установка за одну перекодировку (03.12.2026)
            return
    if dry:
        return
    if game_running():
        sys.exit('Игра запущена — не пишу. Закрой и запусти снова.')
    by_paz = {}
    for name, e, b, q, tempo in ok:
        by_paz.setdefault(e['paz'], []).append((e, b))
    # «-» в текст-правки.tsv (крик/стон — звук оригинала), а в игре с прошлой установки наш звук:
    # возвращаем английский оригинал из оригинал-англ (03.12.2026)
    minus = {(x['ключ'], x['голос']) for x in csv.DictReader(open(os.path.join(HERE, 'текст-правки.tsv'),
             encoding='utf-8'), delimiter='\t') if x['текст'].strip() == '-'}
    back = 0
    for r in rows:
        if (r['ключ'], r['голос']) not in minus or os.path.exists(os.path.join(DONE, r['голос'], r['ключ'] + '.ogg')):
            continue
        e = by_stem.get((r['голос'] + '_' + r['ключ']).lower())
        c = A._orig_copy(e) if e else None
        if c and os.path.exists(c) and os.path.getsize(c) == e['comp']:
            by_paz.setdefault(e['paz'], []).append((e, open(c, 'rb').read()))
            back += 1
    print('вернуть английский оригинал (крики/стоны): %d' % back)
    for paz, items in by_paz.items():
        st = os.stat(paz)
        ctime = st.st_ctime
        with open(paz, 'r+b') as f:
            for e, b in items:
                f.seek(e['offset'])
                f.write(b + b'\0' * (e['comp'] - len(b)))
        os.utime(paz, ns=(st.st_atime_ns, st.st_mtime_ns))
        set_creation_time(paz, ctime)
        print('записано в %s: %d реплик' % (paz, len(items)))
    print('готово. Откат — Steam → Проверить целостность файлов.')
    stage('Установка в игру', 'ГОТОВО: записано %d реплик, %d остались английскими' % (len(ok), len(results) - len(ok)))


def export(ok, d):
    """Сборка для раздачи (03.12.2026): готовые .wem одним файлом data-<game|dlc>.bin + manifest-<…>.tsv
    (путь .paz от папки игры, смещение, размер слота, где лежит наш звук в data, SHA-1 английского оригинала
    слота и SHA-1 нашего звука с нулями до слота). Установщик (установщик\\установить.ps1) пишет только туда,
    где лежит ровно этот английский оригинал, — на другой версии игры ничего не испортит. В игру не пишет."""
    import hashlib
    os.makedirs(d, exist_ok=True)
    tag = 'dlc' if A.DLC else 'game'
    data_p, man_p = os.path.join(d, 'data-%s.bin' % tag), os.path.join(d, 'manifest-%s.tsv' % tag)
    n = skipped = 0
    with open(data_p, 'wb') as data, open(man_p, 'w', encoding='utf-8', newline='\n') as man:
        man.write('paz\toffset\tslot\tdata_offset\tdata_length\tsha1_original\tsha1_dub\n')
        for name, e, b, q, tempo in sorted(ok, key=lambda x: (x[1]['paz'], x[1]['offset'])):
            c = A._orig_copy(e)
            if not c or not os.path.exists(c) or os.path.getsize(c) != e['comp']:
                # копии английского этой версии нет (DLC обновили после 25.11: 92 реплики) — «-»: установщик
                # пишет такую реплику, только если у игрока та же версия (0.pamt совпадает, version-*.txt)
                orig = '-'
                skipped += 1
            else:
                orig = hashlib.sha1(open(c, 'rb').read()).hexdigest()
            dub = hashlib.sha1(b + b'\0' * (e['comp'] - len(b))).hexdigest()
            pos = data.tell()
            data.write(b)
            man.write('%s\t%d\t%d\t%d\t%d\t%s\t%s\n' % (os.path.relpath(e['paz'], A.GAME), e['offset'], e['comp'],
                                                       pos, len(b), orig, dub))
            n += 1
    write_version(d)
    print('выгружено: %d реплик в %s, из них без копии оригинала (только для той же версии игры) %d'
          % (n, data_p, skipped))


def write_version(d):
    """version-<game|dlc>.txt: путь к 0.pamt и его SHA-1. 0.pamt мы не трогаем — совпал у игрока, значит та же
    версия игры и места реплик те же: установщик пишет во все слоты, даже где сейчас не английский оригинал
    (старая сборка озвучки, реплики без копии оригинала)."""
    import hashlib
    tag = 'dlc' if A.DLC else 'game'
    rel = os.path.join(A.VOICE, '0.pamt').replace('/', '\\')
    h = hashlib.sha1(open(os.path.join(A.GAME, rel), 'rb').read()).hexdigest()
    with open(os.path.join(d, 'version-%s.txt' % tag), 'w', encoding='utf-8', newline='\n') as f:
        f.write('%s\t%s\n' % (rel, h))


def stage(name, text):
    """Строка для окна «Дубляж — статус» (дубляж-готово\\этапы\\*.txt)."""
    d = os.path.join(DONE, 'этапы')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + '.txt'), 'w', encoding='utf-8') as f:
        f.write(text + '\nобновлено ' + time.strftime('%H:%M:%S'))


def set_creation_time(path, ctime):
    """Вернуть дату создания файла (Windows)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    h = k32.CreateFileW(path, 0x100, 0x7, None, 3, 0x80, None)     # FILE_WRITE_ATTRIBUTES
    if h == -1:
        return
    t = int((ctime + 11644473600) * 10**7)
    ft = wintypes.FILETIME(t & 0xFFFFFFFF, t >> 32)
    k32.SetFileTime(h, ctypes.byref(ft), None, None)
    k32.CloseHandle(h)


if __name__ == '__main__':
    main()
