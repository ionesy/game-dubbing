# -*- coding: utf-8 -*-
"""Переозвучка «тем же голосом» по списку (Anatoly 12.12.2026: правка не меняет голос).
  python тот_же_голос.py <список.tsv: голос, ключ, цель> <папка> [--на-место]
цель: «» — ближе всего к нынешнему (правка текста/ударения/английского), «металл», «высота».
Без --на-место — в папку (проба). С ним — в дубляж-готово, старые в Корзину (.до-правки.ogg),
не переозвученные остаются как были."""
import collections
import csv
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402

TRASH = os.path.join(r'D:\Claude\Корзина', 'до-правки')


def main():
    items = [r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8'), delimiter='\t')]
    out = sys.argv[2]
    in_place = '--на-место' in sys.argv
    pack = {(r['голос'], r['ключ']): r['пакет'] for r in B.read_tsv(B.LIST)}
    groups = collections.defaultdict(list)
    for r in items:
        groups[(r['цель'], pack[(r['голос'], r['ключ'])])].append((r['голос'], r['ключ']))
    moved = []
    if in_place:
        for (v, k) in [(r['голос'], r['ключ']) for r in items]:
            src = os.path.join(B.DONE, v, k + '.ogg')
            if os.path.exists(src):
                os.makedirs(os.path.join(TRASH, v), exist_ok=True)
                dst = os.path.join(TRASH, v, k + '.до-правки.ogg')
                shutil.copyfile(src, dst)
                moved.append((src, dst))
        # генератор делает только недостающие файлы: временно убираем нынешние, но KEEP_FROM читает копии
    # столбец «текст» в списке — свой текст только для этого прогона (женская версия, 14.12.2026):
    # основной текст-правки.tsv не трогаем, генератор берёт его поверх через DUB_TEXT_EXTRA
    if items and items[0].get('текст'):
        os.makedirs(out, exist_ok=True)
        extra = os.path.join(out, 'текст-прогона.tsv')
        with open(extra, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t')
            w.writerow(['ключ', 'голос', 'текст', 'почему'])
            for r in items:
                w.writerow([r['ключ'], r['голос'], r['текст'], 'список прогона'])
        os.environ['DUB_TEXT_EXTRA'] = extra
    done, n = 0, len(items)
    for (goal, pk), lst in groups.items():
        # «текст» — новый текст (перевод по звуку): тембр не с чем сравнить (было «Хм.»), голос держат образец и seed
        env = dict(os.environ, PYTHONIOENCODING='utf-8', DUB_KEEP_VOICE='1', DUB_KEEP_GOAL=goal,
                   DUB_KEEP_SIM='0' if goal == 'текст' else os.environ.get('DUB_KEEP_SIM', '0.85'),
                   DUB_KEYS=','.join(sorted({k for _, k in lst})), DUB_VOICES=','.join(sorted({v for v, _ in lst})))
        if pk == 'dlc':
            env['DUB_PACK'] = 'dlc'
        if in_place:
            env['DUB_KEEP_CUR'] = TRASH      # нынешний звук для сверки тембра — копия в Корзине
            for v, k in lst:
                p = os.path.join(B.DONE, v, k + '.ogg')
                if os.path.exists(p):
                    os.remove(p)
        else:
            env['DUB_DONE'] = out
        print('ШКАЛА %.1f|тот же голос: %s %s, %d реплик|' % (100 * done / n, goal or 'правка', pk, len(lst)), flush=True)
        # ход — по готовым файлам, раз в 10 с (иначе шкала стоит на 0 %% всю первую группу — Anatoly 12.12.2026)
        dst = B.DONE if in_place else out
        have = lambda: sum(os.path.exists(os.path.join(dst, v, k + '.ogg')) for v, k in lst)     # noqa: E731
        h0 = have()
        while True:     # код 3 — генератор вышел из-за роста памяти и ждёт перезапуска (12.12.2026: 77 из 183)
            pr = subprocess.Popen([sys.executable, os.path.join(HERE, 'генератор.py')], env=env)
            while pr.poll() is None:
                time.sleep(10)
                print('ШКАЛА %.1f|тот же голос: %d из %d|' % (100 * (done + have()) / n, done + have(), n), flush=True)
            if pr.returncode != 3:
                break
        done += len(lst)
    back = 0
    for src, old in moved:
        if not os.path.exists(src):
            shutil.copyfile(old, src)
            back += 1
    print('ШКАЛА 100|готово, не переозвучено (остались прежние): %d|' % back, flush=True)


if __name__ == '__main__':
    main()
