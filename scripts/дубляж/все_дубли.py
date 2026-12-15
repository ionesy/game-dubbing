# -*- coding: utf-8 -*-
"""«Тот же голос», но каждый дубль (все seed) — отдельным файлом <ключ>.<вид>-<seed>.ogg (DUB_KEEP_ALL=1),
чтобы выбрать лучший своей проверкой (женская версия, 15.12.2026). Аргументы — как у тот_же_голос.py."""
import os
import runpy
import sys

os.environ['DUB_KEEP_ALL'] = '1'
sys.argv = [os.path.join(os.path.dirname(os.path.abspath(__file__)), 'тот_же_голос.py')] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
