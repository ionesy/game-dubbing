"""Шаг 5 (03.12.2026): где английский актёр говорит не то, что в английском субтитре (а значит и наш перевод не о том).
Whisper (en) по всем оригиналам с субтитром ≥ 15 букв, сходство по буквам с субтитром.
Отчёт: дубляж-готово\звук-субтитры.tsv (продолжает с места). Ниже 0,6 — кандидаты на свой перевод по звуку.
Только читает."""
import csv
import difflib
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

REP = os.path.join(O.DONE, 'звук-субтитры.tsv')


def letters(t):
    return re.sub(r'[^a-z]', '', t.lower())


def main():
    import torch
    from scipy.signal import resample_poly
    import генератор as G
    import проверка as P
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    done = set()
    if os.path.exists(REP):
        done = {(r['голос'], r['ключ']) for r in csv.DictReader(open(REP, encoding='utf-8'), delimiter='\t')}
    jobs = []
    for pack, r in O.rows_all():
        v, k = r['голос'], r['ключ']
        if (v, k) in done or k not in en or not os.path.exists(O.wem_path(pack, v, k)):
            continue
        sub = clean_en(en[k][1])
        if len(letters(sub)) >= 15:
            jobs.append((pack, v, k, sub, r['текст']))
    new = not os.path.exists(REP)
    out = open(REP, 'a', encoding='utf-8', newline='')
    wr = csv.writer(out, delimiter='\t')
    if new:
        wr.writerow(['сходство', 'пакет', 'голос', 'ключ', 'субтитр', 'звук', 'перевод'])
    asr = P.Asr()
    tmp = os.path.join(tempfile.gettempdir(), 'cd_sub.wav')
    B = 16
    for i in range(0, len(jobs), B):
        if O.stop_requested():
            O.say('остановлено'); return
        O.wait_game(G)
        part = jobs[i:i + B]
        waves = []
        for pack, v, k, _, _ in part:
            O.decode(O.wem_path(pack, v, k), tmp)
            a, sr = O.load(tmp)
            waves.append(resample_poly(a, 16000, sr).astype('float32') if sr != 16000 else a)
        feats = asr.proc(waves, sampling_rate=16000, return_tensors='pt').input_features
        with torch.inference_mode():
            ids = asr.model.generate(feats.to('cuda', torch.float16), language='en', task='transcribe', max_new_tokens=160)
        heard = asr.proc.batch_decode(ids, skip_special_tokens=True)
        for (pack, v, k, sub, ru), h in zip(part, heard):
            a, b = letters(sub), letters(h)
            ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if b else 0.0
            wr.writerow(['%.2f' % ratio, pack, v, k, sub, h.strip(), ru])
        out.flush()
        n = i + len(part)
        if n % 480 < B or n == len(jobs):
            O.progress(n, len(jobs), 'звук против субтитров')
    O.say('сверка готова: %d' % len(jobs))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
