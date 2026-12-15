r"""Вопросительная интонация (03.12.2026, Anatoly: «многие вопросы звучат как утверждения»; проба — «А, как оригинал»).
Генератор теперь для вопросов делает несколько чистых дублей и берёт мелодию, ближе всего к оригиналу (интонация.py).
--оценить   — у всех озвученных вопросов: похожесть мелодии «сейчас» на оригинал + изменилась ли разметка
              (ударения/«ё») → дубляж-готово\вопросы-оценка.tsv. Без видеокарты, в 4 процесса.
--выбрать N — на переозвучку: разметка изменилась или мелодия < N (по умолчанию 0.4) → дубляж-готово\вопросы-ключи.txt
--убрать    — прежние .ogg в Корзину (Корзина\дубляж-улучшения\вопросы\<голос>\), ключи для генератора.
--прослушка — 20 случайных: было / стало / оригинал → Примеры\Прослушка 03.12\Вопросы."""
import csv
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

SCORE = os.path.join(O.DONE, 'вопросы-оценка.tsv')
KEYS = os.path.join(O.DONE, 'вопросы-ключи.txt')
OLD = os.path.join(O.BIN, 'вопросы')


def _sim(job):
    import интонация as I
    pack, v, k = job
    tmp = os.path.join(tempfile.gettempdir(), 'cd_q_%d.wav' % os.getpid())
    try:
        o = O.decode(O.wem_path(pack, v, k), tmp)
        return job, I.similarity(I.contour_file(O.ogg_path(v, k)), I.contour_file(o))
    except Exception:
        return job, -2.0


def score():
    import генератор as G
    from ruaccent import RUAccent
    from сопоставить import load_lines
    from concurrent.futures import ProcessPoolExecutor
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    fem = G.female_voices()
    man = O.manual_set()
    jobs, fix = [], {}
    raw_c = {}
    for pack, r in O.rows_all():
        v, k = r['голос'], r['ключ']
        if (v, k) in man or not os.path.exists(O.ogg_path(v, k)):
            continue
        text = G.ru_text(r, fem)
        if '?' not in text:
            continue
        if text not in raw_c:
            raw_c[text] = acc.process_all(text)
        raw = raw_c[text]
        import ударения2 as U
        old = G.fix_stress(G._fix_vse(text, raw))
        new = G.fix_vse(text, raw, en[k][1] if k in en else '')
        fix[(pack, v, k)] = '1' if U.norm(old) != U.norm(new) else ''
        jobs.append((pack, v, k))
    O.say('вопросов: %d, разметка изменилась у %d' % (len(jobs), sum(1 for x in fix.values() if x)))
    done = 0
    with open(SCORE, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['пакет', 'голос', 'ключ', 'мелодия', 'разметка'])
        with ProcessPoolExecutor(4) as pool:
            for job, s in pool.map(_sim, jobs, chunksize=20):
                w.writerow(list(job) + ['%.3f' % s, fix[job]])
                done += 1
                if done % 100 == 0:
                    f.flush()
                    O.progress(done, len(jobs), 'оценка мелодии вопросов')
    O.say('оценено: %d' % done)


def choose(th=0.4):
    rows = list(csv.DictReader(open(SCORE, encoding='utf-8'), delimiter='\t'))
    pick = [r for r in rows if r['разметка'] or float(r['мелодия']) < th]
    with open(KEYS, 'w', encoding='utf-8') as f:
        for r in pick:
            f.write('\t'.join((r['пакет'], r['голос'], r['ключ'], r['мелодия'], r['разметка'])) + '\n')
    import numpy as np
    s = np.array([float(r['мелодия']) for r in rows])
    O.say('вопросов %d; мелодия: медиана %.2f, < 0.2: %d, < 0.4: %d, < 0.6: %d; разметка: %d; на переозвучку %d'
          % (len(rows), np.median(s), (s < 0.2).sum(), (s < 0.4).sum(), (s < 0.6).sum(),
             sum(1 for r in rows if r['разметка']), len(pick)))


def recs():
    return [ln.rstrip('\n').split('\t') for ln in open(KEYS, encoding='utf-8') if ln.strip()]


def take_out():
    n = 0
    for pack, v, k, *_ in recs():
        src = O.ogg_path(v, k)
        if os.path.exists(src):
            dst = os.path.join(OLD, v, k + '.ogg')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(dst):
                dst = os.path.join(OLD, v, k + '.промежуточный.ogg')
            os.replace(src, dst)
            n += 1
    with open(os.path.join(O.BIN, 'вопросы-ключи.txt'), 'w', encoding='utf-8') as f:
        f.write(','.join(sorted({r[2] for r in recs()})))
    O.say('убрано прежних: %d' % n)


def listen():
    import random
    import интонация as I
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Вопросы')
    os.makedirs(out, exist_ok=True)
    rows = {(r['голос'], r['ключ']): r for p, r in O.rows_all()}
    ok = [r for r in recs() if os.path.exists(O.ogg_path(r[1], r[2])) and os.path.exists(os.path.join(OLD, r[1], r[2] + '.ogg'))]
    random.seed(9)
    lst = []
    for i, (pack, v, k, s_old, fx) in enumerate(random.sample(ok, min(20, len(ok))), 1):
        t = rows[(v, k)]['текст']
        base = '%02d %s' % (i, O.safe(t, 40))
        o = O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
        shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
        shutil.copy(os.path.join(OLD, v, k + '.ogg'), os.path.join(out, base + ' — было.ogg'))
        s_new = I.similarity(I.contour_file(O.ogg_path(v, k)), I.contour_file(o))
        lst.append('%02d  мелодия было %.2f → стало %.2f  %s' % (i, float(s_old), s_new, t))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        'Вопросы: мелодия — похожесть на оригинал (1 — как оригинал). Послушай «стало».\n\n' + '\n'.join(lst) + '\n')
    miss = sum(1 for r in recs() if not os.path.exists(O.ogg_path(r[1], r[2])))
    O.say('прослушка: %d; без звука: %d' % (len(lst), miss))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1] if len(sys.argv) > 1 else ''
    if a == '--оценить':
        score()
    elif a == '--выбрать':
        choose(float(sys.argv[2]) if len(sys.argv) > 2 else 0.4)
    elif a == '--убрать':
        take_out()
    elif a == '--прослушка':
        listen()
