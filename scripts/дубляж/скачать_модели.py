# -*- coding: utf-8 -*-
"""Скачать новые модели для пробы (12.12.2026, с разрешения Anatoly):
VoxCPM2 (openbmb, Apache-2.0, ~5 ГБ) и Fun-CosyVoice3 0.5B (FunAudioLLM, Apache-2.0, ~7 ГБ без TensorRT-файлов).
Кладёт в голоса\\hf (HF_HOME). Ход — строки «ШКАЛА процент|что|осталось» для jobs\\modeli.ps1."""
import os
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ['HF_HOME'] = os.path.join(ROOT, 'голоса', 'hf')
os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
from huggingface_hub import HfApi, snapshot_download  # noqa: E402

import sys
JOBS_ALL = [
    ('openbmb/VoxCPM2', None),
    # TensorRT (fp32.onnx) и пакетный токенизатор нужны только на Linux — не качаем
    ('FunAudioLLM/Fun-CosyVoice3-0.5B-2512', ['*.yaml', '*.json', '*.txt', '*.md', 'llm.pt', 'llm.rl.pt', 'flow.pt',
                                             'hift.pt', 'campplus.onnx', 'speech_tokenizer_v3.onnx',
                                             'CosyVoice-BlankEN/*']),
    # FireRedTTS2 (12.12.2026): для одиночных фраз нужен только llm_pretrain.pt (llm_posttrain — для диалогов)
    ('FireRedTeam/FireRedTTS2', ['*.json', '*.md', 'llm_pretrain.pt', 'codec.pt', 'Qwen2.5-1.5B/*']),
]
JOBS = [j for j in JOBS_ALL if len(sys.argv) < 2 or j[0] in sys.argv[1:]]


def want(name, pats):
    import fnmatch
    return pats is None or any(fnmatch.fnmatch(name, p) for p in pats)


def folder_size(d):
    t = 0
    for p, _, fs in os.walk(d):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(p, f))
            except OSError:
                pass
    return t


api = HfApi()
total = 0
for repo, pats in JOBS:
    info = api.model_info(repo, files_metadata=True)
    total += sum(s.size or 0 for s in info.siblings if want(s.rfilename, pats))
hub = os.path.join(os.environ['HF_HOME'], 'hub')
dirs = [os.path.join(hub, 'models--' + r.replace('/', '--')) for r, _ in JOBS]
start_sizes = sum(folder_size(d) for d in dirs if os.path.isdir(d))
t0 = time.time()
done = [False]


def report():
    while not done[0]:
        now = sum(folder_size(d) for d in dirs if os.path.isdir(d))
        got = max(now - start_sizes, 0)
        pct = min(99.0, 100.0 * now / total) if total else 0
        el = time.time() - t0
        rate = got / el if el > 5 else 0
        eta = ''
        if rate > 0:
            m = (total - now) / rate / 60
            eta = '~%d мин' % max(1, round(m)) if m < 90 else '~%.1f ч' % (m / 60)
        print('ШКАЛА %.1f|скачано %.1f из %.1f ГБ (%.0f МБ/с)|%s' % (pct, now / 1e9, total / 1e9, rate / 1e6, eta),
              flush=True)
        time.sleep(5)


th = threading.Thread(target=report, daemon=True)
th.start()
for repo, pats in JOBS:
    print('качаю', repo, flush=True)
    p = snapshot_download(repo, allow_patterns=pats)
    print('готово', repo, '→', p, flush=True)
done[0] = True
print('ШКАЛА 100|модели скачаны|', flush=True)
