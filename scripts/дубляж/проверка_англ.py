# -*- coding: utf-8 -*-
"""Ищет английские куски в начале готовых реплик.

F5 иногда сначала повторяет хвост английского образца и только потом говорит
по-русски (Тростниковый Демон, 19.11.2026). Whisper с language='ru' такой
кусок «переводит» и пропускает, поэтому первую половину записи распознаём
без подсказки языка: латиница в ответе — беда «английский».
Отчёт: дубляж-готово\\проверка-англ.tsv. Запуск: python дубляж\\проверка_англ.py [--голос X]
"""
import csv
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import проверка as P        # noqa: E402
import архив as A           # noqa: E402  (A.LINES: игра или DLC)
import torch                # noqa: E402
import язык_начала as L     # noqa: E402

# у DLC свой отчёт: исправитель берёт текст реплик из своего пакета (02.12.2026)
REPORT = os.path.join(P.DONE, 'проверка-англ' + ('-dlc' if A.DLC else '') + '.tsv')
STOP = os.path.join(P.DONE, 'СТОП-проверка')     # кнопка «Стоп» шкалы — мягкая остановка


def first_half_text(asr, waves):
    halves = [w[:max(len(w) // 2, 16000)] for w in waves]
    f = asr.proc(halves, sampling_rate=16000, return_tensors='pt').input_features
    with torch.inference_mode():
        ids = asr.model.generate(f.to('cuda', torch.float16), task='transcribe', max_new_tokens=80)
    return asr.proc.batch_decode(ids, skip_special_tokens=True)


def is_english(text):
    return len(re.findall(r'[A-Za-z]', text)) >= 6


def main():
    only = sys.argv[sys.argv.index('--голос') + 1] if '--голос' in sys.argv else None
    import генератор as G
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')
            if r['голос'] and (not only or r['голос'] == only)]
    todo = [(r, os.path.join(P.DONE, r['голос'], r['ключ'] + '.ogg')) for r in rows]
    todo = [(r, p) for r, p in todo if os.path.exists(p)]
    if '--после' in sys.argv:           # только озвученное после этого времени (unix-время), 20.11.2026
        since = float(sys.argv[sys.argv.index('--после') + 1])
        todo = [(r, p) for r, p in todo if os.path.getmtime(p) > since]
    full = '--полная' in sys.argv       # + старая проверка (обрыв, конец, текст)
    stage_name, report = 'Проверка на английский', REPORT
    if '--доля' in sys.argv:
        import zlib
        i_part, n_parts = map(int, sys.argv[sys.argv.index('--доля') + 1].split('/'))
        todo = [(r, p) for r, p in todo if zlib.crc32((r['голос'] + r['ключ']).encode()) % n_parts == i_part - 1]
        stage_name += ' (часть %d из %d)' % (i_part, n_parts)
        report = REPORT[:-4] + '-%d.tsv' % i_part
    # продолжение с места остановки: что уже проверено — в <отчёт>.сделано
    resume = '--продолжить' in sys.argv and not only
    done_file = report[:-4] + '.сделано'
    done = set()
    if resume and os.path.exists(done_file):
        done = set(open(done_file, encoding='utf-8').read().split())
        todo = [(r, p) for r, p in todo if r['голос'] + '/' + r['ключ'] not in done]
    female = G.female_voices()
    if os.path.exists(STOP):
        os.remove(STOP)
    quiet = '--тихо' in sys.argv        # паузы между порциями — видеокарта не на пределе
    print('проверить: %d' % len(todo), flush=True)
    os.makedirs(os.path.join(P.DONE, 'этапы'), exist_ok=True)
    while G.game_running():
        open(os.path.join(P.DONE, 'этапы', stage_name + '.txt'), 'w', encoding='utf-8').write(
            'ПАУЗА: запущена игра\nобновлено ' + time.strftime('%H:%M:%S'))
        time.sleep(15)
    asr = P.Asr()
    # проба по одному голосу пишет отдельный отчёт — не затирать общий (19.11.2026)
    path = report if not only else REPORT[:-4] + '-' + only + '.tsv'
    new = not (resume and os.path.exists(path))
    out = open(path, 'a' if not new else 'w', encoding='utf-8', newline='')
    dn = open(done_file, 'a' if resume else 'w', encoding='utf-8')
    wr = csv.writer(out, delimiter='\t')
    if new:
        wr.writerow(['ключ', 'голос', 'беда', 'распознано', 'ожидалось'])
    # DUB_BATCH — порция; меньше порция — короче рывки нагрузки (видео не дёргается)
    bad, t0, B = 0, time.time(), int(os.environ.get('DUB_BATCH', '16'))
    # DUB_LOAD=0.6 — видеокарта работает 60% времени, остальное отдыхает (20.11.2026:
    # Anatoly смотрит видео параллельно, общая нагрузка ~80%)
    load = float(os.environ.get('DUB_LOAD', '1'))
    tb = None
    for i in range(0, len(todo), B):
        if tb is not None and load < 1:
            time.sleep((time.time() - tb) * (1 / load - 1))
        elif quiet:
            time.sleep(0.4)
        tb = time.time()
        if os.path.exists(STOP):
            os.remove(STOP)
            print('остановлено', flush=True)
            sys.exit(4)
        if i % (B * 10) == 0 and G.game_running():
            sys.exit(3)                 # игра запущена — выходим, кнопка запустит снова после игры
        part = todo[i:i + B]
        loaded = [P.load16(p, True) for _, p in part]
        waves = [w for w, _ in loaded]
        heard = first_half_text(asr, waves)
        ru = asr(waves) if full else [None] * len(part)
        for (r, p), h, hr, (_, tl) in zip(part, heard, ru, loaded):
            text = G.ru_text(r, female)     # с правками перевода и женским родом, как у генератора
            # латиница, похожая на транслит русского, — русская речь, не беда (20.11.2026)
            eng = is_english(h) and L.translit_sim(h, text) < 0.7
            j = 'начало' if eng else (P.verdict(text, hr, tl) if full else '')
            if j:
                bad += 1
                wr.writerow([r['ключ'], r['голос'], j, (h if j == 'начало' else hr).strip(), text])
            dn.write(r['голос'] + '/' + r['ключ'] + '\n')
        out.flush(); dn.flush()
        n = i + len(part)
        if n % 960 < B or n == len(todo):
            sp = (time.time() - t0) / n
            msg = '%d из %d (%.0f%%), плохих %d, осталось ~%.0f мин' % (
                n, len(todo), 100.0 * n / len(todo), bad, (len(todo) - n) * sp / 60)
            print(msg, flush=True)
            d = os.path.join(P.DONE, 'этапы')
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, stage_name + '.txt'), 'w', encoding='utf-8').write(
                msg + '\nобновлено ' + time.strftime('%H:%M:%S'))
    print('готово: проверено %d, с английским %d' % (len(todo), bad))


if __name__ == '__main__':
    main()
