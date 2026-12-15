# -*- coding: utf-8 -*-
"""Посох, Харзек и реплика босса 38 — голосом Атора с эхом (Anatoly 12.12.2026: «голос Атора подходит, переделай всех»).
Образец — файл:antumbra_ru_4 (голоса-правки.tsv), потом эхо.py. Старые файлы — в Корзину (.до-атора.ogg);
если генератор какую-то реплику не сделал, старый файл возвращается на место."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DONE = os.path.join(ROOT, 'дубляж-готово')
TRASH = os.path.join(r'D:\Claude\Корзина', 'до-атора')
PY = sys.executable

ITEMS = {'unique_antumbrastaff': None, 'unique_antumbrakharzek': None,
         'unique_bloodwalkercrussis': ['blood_golem_9000_new_boss_00_00008']}


def bar(p, what):
    print('ШКАЛА %.1f|%s|' % (p, what), flush=True)


def main():
    moved = []
    for v, keys in ITEMS.items():
        d = os.path.join(DONE, v)
        for f in sorted(os.listdir(d)):
            if not f.endswith('.ogg') or (keys and f[:-4] not in keys):
                continue
            os.makedirs(os.path.join(TRASH, v), exist_ok=True)
            dst = os.path.join(TRASH, v, f[:-4] + '.до-атора.ogg')
            shutil.move(os.path.join(d, f), dst)
            moved.append((os.path.join(d, f), dst))
    print('убрано в Корзину: %d' % len(moved), flush=True)
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    bar(5, 'Посох и босс — озвучка')
    subprocess.run([PY, os.path.join(HERE, 'генератор.py')],
                   env=dict(env, DUB_VOICES='unique_antumbrastaff,unique_bloodwalkercrussis'))
    bar(40, 'Харзек (DLC) — озвучка')
    subprocess.run([PY, os.path.join(HERE, 'генератор.py')],
                   env=dict(env, DUB_VOICES='unique_antumbrakharzek', DUB_PACK='dlc'))
    back = 0
    for cur, old in moved:
        if not os.path.exists(cur):
            shutil.copyfile(old, cur)
            back += 1
    print('не переозвучено, возвращено старых: %d' % back, flush=True)
    bar(90, 'эхо')
    subprocess.run([PY, os.path.join(HERE, 'эхо.py'), 'unique_antumbrastaff', 'unique_antumbrakharzek',
                    'unique_bloodwalkercrussis'], env=env)
    bar(100, 'готово: %d реплик, возвращено старых %d' % (len(moved) - back, back))


if __name__ == '__main__':
    main()
