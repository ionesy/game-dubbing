"""Шаг 2 (03.12.2026).
A. Machine Mantis «Цель не обнаружена.» — образец: оригинал самой реплики; 3 варианта на прослушку (в дубляж не пишет).
B. Реплики, не влезшие в слот игры (остались английскими при установке 02.12): переозвучить короче
   (длина ≈ оригинал ×0,95…0,8), проверить распознаванием и тем, что после перекодировки Wwise влезают.
   Влезло и чисто — заменить в дубляж-готово (старое — Корзина\дубляж-улучшения\не-влезли\).
   В игру не пишет: установка — после «да» Anatoly."""
import csv
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

OUT = os.path.join(O.OUT_ROOT, 'Прослушка 03.12')


def not_fitted():
    """Имена «голос_ключ», не влезшие при последней установке (02.12, 21:40–22:10)."""
    names = set()
    for r in csv.reader(open(os.path.join(O.DONE, 'установка.tsv'), encoding='utf-8'), delimiter='\t'):
        if len(r) >= 7 and r[0].startswith('02.12 2') and r[0][6:8] in ('21', '22') and r[6] == 'не влезло':
            if r[0] >= '02.12 21:40':
                names.add(r[1])
    return names


def main():
    rows = O.rows_all()
    by_name = {(r['голос'] + '_' + r['ключ']): (pack, r) for pack, r in rows}
    gen = O.Gen()
    import генератор as G
    O.wait_game(G)
    tmp = tempfile.mkdtemp(prefix='cd_short_')
    # A. Mantis
    v, k = 'unique_machinemantis', 'quest_orcneutralzone_closedialog_00001'
    d = os.path.join(OUT, 'Machine Mantis')
    os.makedirs(d, exist_ok=True)
    o = O.decode(O.wem_path('игра', v, k), os.path.join(d, 'Цель не обнаружена — оригинал.wav'))
    ow, osr = O.load(o)
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    text = 'Цель не обнаружена.'
    o_live = O.lively(ow, osr)
    got = []
    for wav, sr, cfg, seed in gen.takes(o, clean_en(en[k][1]) if k in en else '', text,
                                        G.target_seconds(len(ow) / osr, text),
                                        [(2.0, 42), (3.0, 42), (2.0, 7), (3.0, 7), (3.0, 2024), (2.0, 2024)]):
        got.append((bool(gen.heard_ok(text, wav, sr)), O.live_dist(O.lively(wav, sr), o_live), wav, sr, cfg, seed))
    got.sort(key=lambda x: (x[0], x[1]))
    for letter, (bad, dist, wav, sr, cfg, seed) in zip('АБВ', got[:3]):
        O.sf.write(os.path.join(d, 'Цель не обнаружена — вариант %s (cfg %.0f, seed %d).ogg' % (letter, cfg, seed)),
                   wav, sr, format='OGG', subtype='VORBIS')
    O.say('Mantis: 3 варианта')
    # B. не влезшие
    import архив as A
    import в_игру as V
    names = sorted(n for n in not_fitted() if n in by_name)
    entries = {}
    for pack, voice in (('игра', '0006'), ('dlc', 'dlc/dlc_01/0006')):
        files, _ = A.read_pamt(voice)
        for f in files:
            if f['path'].endswith('.wem'):
                entries[(pack, f['path'].split('/')[-1][:-4].lower())] = f
    log = open(os.path.join(O.DONE, 'не-влезли-переделка.tsv'), 'a', encoding='utf-8')
    ok = 0
    for i, name in enumerate(names, 1):
        if O.stop_requested():
            O.say('остановлено'); return
        O.wait_game(G)
        O.progress(i, len(names), 'не влезшие: ' + name)
        pack, r = by_name[name]
        v, k = r['голос'], r['ключ']
        e = entries.get((pack, name.lower()))
        wem = O.wem_path(pack, v, k)
        if not e or not os.path.exists(wem):
            log.write('%s\tнет слота или оригинала\n' % name); continue
        o = O.decode(wem, os.path.join(tmp, 'o.wav'))
        ow, osr = O.load(o)
        game = len(ow) / osr
        text = gen.text(r)
        if not any(c.isalpha() for c in text):
            continue
        o_live = O.lively(ow, osr)
        done = False
        for scale in (0.95, 0.85, 0.75):
            takes = gen.takes(o, clean_en(en[k][1]) if k in en else '', text, game * scale,
                              [(3.0, 42), (2.0, 42), (3.0, 7)])
            cands = []
            for wav, sr, cfg, seed in takes:
                if gen.heard_ok(text, wav, sr):
                    continue
                cands.append((O.live_dist(O.lively(wav, sr), o_live), wav, sr, cfg, seed))
            for dist, wav, sr, cfg, seed in sorted(cands, key=lambda x: x[0]):
                p = os.path.join(tmp, name + '.ogg')
                O.sf.write(p, wav, sr, format='OGG', subtype='VORBIS')
                res = V.process_part([(name, p, e)], 900 + i)
                if res and res[0][2] is not None:
                    O.backup(v, k, 'не-влезли')
                    O.write_ogg(v, k, wav, sr)
                    log.write('%s\tвлезло\t×%.2f\tcfg %.0f seed %d\t%s\n' % (name, scale, cfg, seed, res[0][3]))
                    ok += 1
                    done = True
                    break
            if done:
                break
        if not done:
            log.write('%s\tне вышло\n' % name)
        log.flush()
    shutil.rmtree(tmp, ignore_errors=True)
    O.say('не влезшие: переделано %d из %d' % (ok, len(names)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
