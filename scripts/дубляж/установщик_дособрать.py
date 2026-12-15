r"""Дособрать установщик DLC (03.12.2026): 92 реплики DLC, у которых нет копии английского оригинала этой
версии (DLC обновили после 25.11, копии в оригинал-англ старые), не попали в manifest-dlc.tsv.
Перекодирует только их (как в_игру.py), дописывает в data-dlc.bin и manifest-dlc.tsv с sha1_original «-»,
и пишет version-game.txt / version-dlc.txt (SHA-1 0.pamt). В игру не пишет."""
import csv
import hashlib
import os
import sys

os.environ['DUB_PACK'] = 'dlc'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import архив as A          # noqa: E402
import в_игру as V         # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), 'установщик', 'data')   # данные лежат в установщик\data (с 03.12.2026)


def main():
    man_p, data_p = os.path.join(OUT, 'manifest-dlc.tsv'), os.path.join(OUT, 'data-dlc.bin')
    have = {tuple(l.split('\t')[:2]) for l in open(man_p, encoding='utf-8').read().splitlines()[1:]}
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t') if r['голос']]
    files, _ = A.read_pamt(A.VOICE)
    by = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    jobs = []
    for r in rows:
        ogg = os.path.join(V.DONE, r['голос'], r['ключ'] + '.ogg')
        e = by.get((r['голос'] + '_' + r['ключ']).lower())
        if os.path.exists(ogg) and e and e['comp'] == e['orig'] \
                and (os.path.relpath(e['paz'], A.GAME), str(e['offset'])) not in have:
            jobs.append((r['голос'] + '_' + r['ключ'], ogg, e))
    print('не хватает в установщике DLC: %d' % len(jobs), flush=True)
    res = V.process_part(jobs, 950) if jobs else []
    n = bad = 0
    with open(data_p, 'ab') as data, open(man_p, 'a', encoding='utf-8', newline='\n') as man:
        for name, e, b, q, tempo in res:
            if b is None:
                bad += 1
                continue
            dub = hashlib.sha1(b + b'\0' * (e['comp'] - len(b))).hexdigest()
            pos = data.tell()
            data.write(b)
            man.write('%s\t%d\t%d\t%d\t%d\t-\t%s\n' % (os.path.relpath(e['paz'], A.GAME), e['offset'], e['comp'],
                                                     pos, len(b), dub))
            n += 1
    V.write_version(OUT)
    A.DLC, A.VOICE = False, '0006'
    V.write_version(OUT)
    print('дописано: %d, не влезло: %d; version-game.txt, version-dlc.txt записаны' % (n, bad))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
