"""Шаг 4 (03.12.2026): живость интонации.
--скан      — для каждой реплики: разброс тона/громкости у оригинала и у нашей (процессор, 6 потоков) →
              дубляж-готово\живость.tsv.
--переделать N — N самых «ровных» относительно оригинала (наш разброс тона < 60% оригинального, оригинал живой
              ≥ 5 полутонов, ≥ 15 букв): 5 дублей по образцу-оригиналу (cfg 2/3), берём чистый и самый близкий по
              живости, не выше оригинала по тону; заменяем, только если заметно ближе (на 30%+).
              Журнал — дубляж-готово\живость-переделка.tsv; прежние — Корзина\дубляж-улучшения\живость\;
              20 случайных было/стало/оригинал — Примеры\Прослушка 03.12\Живость\. В игру не пишет."""
import csv
import os
import random
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'инструменты', 'dnsmos'))
import dnsmos as M      # noqa: E402  (оценка естественности, против «металла»)

SCAN = os.path.join(O.DONE, 'живость.tsv')
LOG = os.path.join(O.DONE, 'живость-переделка.tsv')
SKIP_VOICES = {'unique_antumbraarchon'}         # эхо, одобрено


def measure(job):
    pack, v, k = job
    try:
        t = os.path.join(tempfile.gettempdir(), 'cd_live_%d.wav' % os.getpid())
        O.decode(O.wem_path(pack, v, k), t)
        ow, osr = O.load(t)
        w, sr = O.load(O.ogg_path(v, k))
        return pack, v, k, O.lively(ow, osr), O.lively(w, sr), len(ow) / osr
    except Exception:
        return pack, v, k, None, None, 0


def scan():
    import генератор as G
    rows = O.rows_all()
    jobs = [(pack, r['голос'], r['ключ']) for pack, r in rows
            if os.path.exists(O.ogg_path(r['голос'], r['ключ'])) and os.path.exists(O.wem_path(pack, r['голос'], r['ключ']))]
    done = set()
    if os.path.exists(SCAN):
        done = {(r['голос'], r['ключ']) for r in csv.DictReader(open(SCAN, encoding='utf-8'), delimiter='\t')}
    jobs = [j for j in jobs if (j[1], j[2]) not in done]
    new = not os.path.exists(SCAN)
    out = open(SCAN, 'a', encoding='utf-8', newline='')
    if new:
        out.write('пакет\tголос\tключ\tориг_тон\tориг_гр\tнаш_тон\tнаш_гр\tсек\n')
    n = 0
    with ProcessPoolExecutor(6) as ex:
        for pack, v, k, o, u, sec in ex.map(measure, jobs, chunksize=32):
            n += 1
            if o:
                out.write('%s\t%s\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\n' % (pack, v, k, o[0], o[1], u[0], u[1], sec))
            if n % 500 == 0:
                out.flush()
                O.progress(n, len(jobs), 'замер живости')
                if O.stop_requested():
                    O.say('остановлено'); return
                if G.game_running():
                    O.say('ПАУЗА запущена игра'); out.flush()
                    while G.game_running():
                        import time
                        time.sleep(30)
    out.close()
    O.say('замер готов: %d' % n)


def redo(N):
    import генератор as G
    import подбор as S
    from сопоставить import load_lines
    from образец_f5 import clean_en
    rows = {(r['голос'], r['ключ']): (pack, r) for pack, r in O.rows_all()}
    man = O.manual_set()
    overrides = set()
    for line in open(os.path.join(O.DUB, 'голоса-правки.tsv'), encoding='utf-8'):
        if line.strip() and not line.startswith('#'):
            overrides.add(line.split('\t')[0].split(':')[-1].split('/')[0])
    done = set()
    if os.path.exists(LOG):
        done = {tuple(l.split('\t')[:2]) for l in open(LOG, encoding='utf-8')}
    cand = []
    for r in csv.DictReader(open(SCAN, encoding='utf-8'), delimiter='\t'):
        v, k = r['голос'], r['ключ']
        if v in SKIP_VOICES or v in overrides or (v, k) in man or (v, k) in done or (v, k) not in rows:
            continue
        ot, og, ut, sec = float(r['ориг_тон']), float(r['ориг_гр']), float(r['наш_тон']), float(r['сек'])
        text = rows[(v, k)][1]['текст']
        if ot < 5 or not 0.8 <= sec <= 11 or len(re.sub(r'[^а-яё]', '', text.lower())) < 15:
            continue
        if ut < 0.6 * ot:
            cand.append((ut / ot, v, k, (ot, og), (ut, float(r['наш_гр']))))
    cand.sort()
    cand = cand[:N]
    O.say('ровнее оригинала: берём %d' % len(cand))
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    gen = O.Gen()
    tmp = tempfile.mkdtemp(prefix='cd_live_')
    log = open(LOG, 'a', encoding='utf-8')
    replaced = []
    for i, (ratio, v, k, o_live, u_live) in enumerate(cand, 1):
        if O.stop_requested():
            O.say('остановлено'); break
        O.wait_game(G)
        O.progress(i, len(cand), 'живость: ' + v)
        pack, r = rows[(v, k)]
        o = O.decode(O.wem_path(pack, v, k), os.path.join(tmp, 'o.wav'))
        ow, osr = O.load(o)
        f_orig = S.f0(ow, osr)
        text = gen.text(r)
        old_dist = O.live_dist(u_live, o_live)
        best = None
        for wav, sr, cfg, seed in gen.takes(o, clean_en(en[k][1]) if k in en else '', text,
                                            G.target_seconds(len(ow) / osr, gen.stressed(text)),
                                            [(3.0, 42), (3.0, 7), (2.0, 7), (3.0, 2024), (3.0, 123)]):
            if gen.heard_ok(text, wav, sr):
                continue
            if M.score_wave(wav, sr)['sig'] < 2.9:     # «металл» (Anatoly, 03.12.2026: 2 из 20 на слух)
                continue
            f = S.f0(wav, sr)
            if f_orig and f > max(S.HIGH_MIN, 1.25 * f_orig):
                continue
            dist = O.live_dist(O.lively(wav, sr), o_live)
            if best is None or dist < best[0]:
                best = (dist, wav, sr, cfg, seed)
        if best and best[0] < 0.7 * old_dist:
            O.backup(v, k, 'живость')
            O.write_ogg(v, k, best[1], best[2])
            replaced.append((pack, v, k, r['текст']))
            log.write('%s\t%s\tзаменено\t%.2f→%.2f\tcfg %.0f seed %d\n' % (v, k, old_dist, best[0], best[3], best[4]))
        else:
            log.write('%s\t%s\tоставлено\t%.2f\t%s\n' % (v, k, old_dist, '%.2f' % best[0] if best else 'нет чистого'))
        log.flush()
    # проба на прослушку
    d = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Живость')
    os.makedirs(d, exist_ok=True)
    random.seed(3)
    for j, (pack, v, k, t) in enumerate(random.sample(replaced, min(20, len(replaced))), 1):
        name = '%02d %s — %s' % (j, v, O.safe(t, 35))
        shutil.copy2(os.path.join(O.BIN, 'живость', v + '__' + k + '.ogg'), os.path.join(d, name + ' — было.ogg'))
        shutil.copy2(O.ogg_path(v, k), os.path.join(d, name + ' — стало.ogg'))
        O.decode(O.wem_path(pack, v, k), os.path.join(d, name + ' — оригинал.wav'))
    shutil.rmtree(tmp, ignore_errors=True)
    O.say('живость: заменено %d из %d' % (len(replaced), len(cand)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--скан' in sys.argv:
        scan()
    if '--переделать' in sys.argv:
        redo(int(sys.argv[sys.argv.index('--переделать') + 1]))
