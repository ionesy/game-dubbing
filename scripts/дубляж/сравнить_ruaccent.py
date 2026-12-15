# -*- coding: utf-8 -*-
"""Сравнение ударений двух версий RUAccent на всём тексте дубляжа (13.12.2026: вышла 1.6.0, у нас 1.5.8.3).

Шаг 1, в окружении каждой версии (генератор не нужен, только ruaccent):
    python сравнить_ruaccent.py raw <выход.tsv> [папка_моделей]
  — уникальные тексты из большая-проверка\\список.tsv → что расставил RUAccent (turbo3.1, словарь), как в генераторе.
Шаг 2, в .venv-gpu (нужен генератор — наши правки поверх RUAccent):
    python сравнить_ruaccent.py diff <старое.tsv> <новое.tsv>
  — оба через G.fix_vse; пишет разница.tsv (что изменится в озвучке) и сводку.
Файлы игры и дубляж не трогает."""
import collections
import csv
import os
import re
import sys
import time

csv.field_size_limit(10 ** 8)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.environ.get('RUACC_OUT') or os.path.join(ROOT, 'дубляж-готово', 'ruaccent-1.6')
LIST = os.path.join(ROOT, 'дубляж-готово', 'большая-проверка', 'список.tsv')
STOP = os.path.join(ROOT, 'дубляж-готово', 'СТОП-ruaccent')


def rows():
    return list(csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t'))


def bar(i, n, what, t0):
    pct = 100.0 * i / max(n, 1)
    left = (time.time() - t0) / max(i, 1) * (n - i) / 60
    eta = ('~%d мин' % left) if left < 90 else ('~%.1f ч' % (left / 60))
    print('ШКАЛА %.1f|%s|%s' % (pct, what, eta), flush=True)


def patch_crfsuite():
    """старый RUAccent (rule_engine) открывает модель через pycrfsuite — тот не понимает кириллицу в пути"""
    try:
        import pycrfsuite
    except ImportError:
        return
    import shutil
    import tempfile
    tmp = os.path.join(tempfile.gettempdir(), 'cd-ruaccent-cmp')

    class _Tagger(pycrfsuite.Tagger):
        def open(self, path, *a, **k):
            if not str(path).isascii():
                os.makedirs(tmp, exist_ok=True)
                dst = os.path.join(tmp, os.path.basename(path))
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(path):
                    shutil.copyfile(path, dst)
                path = dst
            return super().open(path, *a, **k)
    pycrfsuite.Tagger = _Tagger


def fix_onnx_inputs(acc):
    """то же, что генератор.fix_onnx_inputs: дописать нулевые token_type_ids, если модель их ждёт"""
    import numpy as np
    for obj in vars(acc).values():
        s = getattr(obj, 'session', None)
        if s is None or not hasattr(s, 'get_inputs'):
            continue
        need = [i.name for i in s.get_inputs()]

        def run(out, feed, *a, _run=s.run, _need=need, **k):
            if 'token_type_ids' in _need and 'token_type_ids' not in feed and 'input_ids' in feed:
                feed = dict(feed, token_type_ids=np.zeros_like(feed['input_ids']))
            return _run(out, feed, *a, **k)
        s.run = run


def step_raw(out, workdir=None):
    patch_crfsuite()
    import ruaccent
    from ruaccent import RUAccent
    acc = RUAccent()
    kw = dict(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    if workdir:
        kw['workdir'] = workdir
    acc.load(**kw)
    fix_onnx_inputs(acc)
    texts = list(dict.fromkeys(r['текст'] for r in rows() if r['текст'].strip()))
    lim = int(os.environ.get('DUB_LIMIT', '0') or 0)
    if lim:
        texts = texts[:lim]
    ver = getattr(ruaccent, '__version__', '?')
    print('RUAccent %s, текстов %d' % (ver, len(texts)), flush=True)
    done = {}
    if os.path.exists(out):     # продолжить с места остановки
        done = {r['текст']: r['ударения'] for r in csv.DictReader(open(out, encoding='utf-8'), delimiter='\t')}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    new = not done
    f = open(out, 'a', encoding='utf-8', newline='')
    w = csv.writer(f, delimiter='\t')
    if new:
        w.writerow(['текст', 'ударения'])
    t0, errs = time.time(), 0
    todo = [t for t in texts if t not in done]
    for i, t in enumerate(todo, 1):
        if os.path.exists(STOP):
            print('остановлено, готово %d из %d' % (len(done) + i - 1, len(texts)), flush=True)
            return
        try:
            s = acc.process_all(t)
        except Exception as e:
            s, errs = 'ОШИБКА ' + repr(e)[:200], errs + 1
        w.writerow([t, s])
        if i % 200 == 0:
            f.flush()
            bar(len(done) + i, len(texts), 'RUAccent %s: %d из %d' % (ver, len(done) + i, len(texts)), t0)
    f.close()
    print('готово: %d текстов, ошибок %d, %.0f мин' % (len(texts), errs, (time.time() - t0) / 60), flush=True)


def words(s):
    return re.findall(r'[А-Яа-яЁё+]+', s)


def step_diff(old_p, new_p):
    sys.path.insert(0, HERE)
    import генератор as G
    old = {r['текст']: r['ударения'] for r in csv.DictReader(open(old_p, encoding='utf-8'), delimiter='\t')}
    new = {r['текст']: r['ударения'] for r in csv.DictReader(open(new_p, encoding='utf-8'), delimiter='\t')}
    by = collections.defaultdict(list)
    for r in rows():
        if r['текст'] in old and r['текст'] in new:
            by[(r['текст'], r.get('английский', ''))].append(r['голос'] + '/' + r['ключ'])
    raw_diff = sum(old[t] != new[t] for t in old if t in new)
    out_rows, word_cnt, errs = [], collections.Counter(), 0
    t0 = time.time()
    for i, ((t, en), keys) in enumerate(by.items(), 1):
        if old[t] == new[t]:
            continue
        if new[t].startswith('ОШИБКА') or old[t].startswith('ОШИБКА'):
            errs += 1
            out_rows.append((len(keys), t, old[t], new[t], 'ошибка', ' '.join(keys[:5])))
            continue
        a, b = G.fix_vse(t, old[t], en), G.fix_vse(t, new[t], en)
        if a == b:
            continue
        wa, wb = words(a), words(b)
        ch = ['%s → %s' % (x, y) for x, y in zip(wa, wb) if x != y] if len(wa) == len(wb) else ['другое число слов']
        for c in ch:
            word_cnt[c.lower()] += len(keys)
        out_rows.append((len(keys), t, a, b, '; '.join(ch), ' '.join(keys[:5])))
        if i % 2000 == 0:
            bar(i, len(by), 'сравнение %d из %d' % (i, len(by)), t0)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'разница.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['реплик', 'текст', 'сейчас (1.5.8.3)', 'станет (1.6.0)', 'слова', 'примеры'])
        for r in sorted(out_rows, key=lambda x: -x[0]):
            w.writerow(r)
    with open(os.path.join(OUT, 'слова.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['замена', 'реплик'])
        for c, n in word_cnt.most_common():
            w.writerow([c, n])
    n_lines = sum(x[0] for x in out_rows)
    msg = ('текстов %d; у RUAccent разошлось %d; после наших правок разница в %d текстах (%d реплик), ошибок %d'
           % (len(old), raw_diff, len(out_rows), n_lines, errs))
    open(os.path.join(OUT, 'итог.txt'), 'w', encoding='utf-8').write(msg + '\n')
    print(msg, flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'raw':
        step_raw(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        step_diff(sys.argv[2], sys.argv[3])
