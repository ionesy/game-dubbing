# -*- coding: utf-8 -*-
"""Автопроверка готового дубляжа распознаванием речи (Whisper large-v3-turbo).

Каждую дубляж-готово\\<голос>\\<ключ>.ogg распознаём по-русски и сверяем
с текстом реплики по буквам:
- «начало» — в начале записи лишнее (английское бормотание из образца);
- «конец»  — в конце не хватает букв текста (съеденное окончание);
- «текст»  — в целом сильно не совпадает;
- «обрыв»  — запись кончается на полной громкости (Whisper слово «додумывает»,
  поэтому смотрим сам звук: пик последних 20 мс > TAIL_PEAK).
Результат: дубляж-готово\\проверка.tsv (ключ, голос, беда, распознано, ожидалось).
Повторный запуск проверяет только новое (что не отмечено в проверено.txt).
Запуск: python дубляж\\проверка.py [--все] [--голос X] [--N 300]
"""
import csv
import difflib
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))

import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402
import torch                # noqa: E402

DONE = os.path.join(ROOT, 'дубляж-готово')
REPORT = os.path.join(DONE, 'проверка.tsv')
CHECKED = os.path.join(DONE, 'проверено.txt')
WHISPER = 'openai/whisper-large-v3-turbo'


def letters(t):
    t = t.lower().replace('ё', 'е')
    return re.sub(r'[^а-яa-z0-9]', '', t)


def judge(expected, heard):
    """Возвращает '' (хорошо) или вид беды."""
    e, h = letters(expected), letters(heard)
    if len(e) < 5:              # «Ну...», «А?» — междометия Whisper пишет как угодно
        return ''
    if not h:
        return 'текст'
    sm = difflib.SequenceMatcher(None, e, h, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size >= 3]
    if not blocks:
        return 'текст'
    ratio = sm.ratio()
    lead_extra = blocks[0].b                       # лишнее в начале записи
    lead_miss = blocks[0].a                        # пропущенное начало текста
    last = blocks[-1]
    tail_miss = len(e) - (last.a + last.size)      # недоговорённый конец текста
    if re.search(r'[a-z]{3,}', heard.lower()[:25]):
        return 'начало'
    if lead_extra >= 5 and lead_extra > lead_miss + 3:
        return 'начало'
    if tail_miss >= 3:
        return 'конец'
    if ratio < 0.6:
        return 'текст'
    return ''


class Asr:
    def __init__(self):
        from transformers import WhisperForConditionalGeneration, WhisperProcessor
        self.proc = WhisperProcessor.from_pretrained(WHISPER)
        self.model = WhisperForConditionalGeneration.from_pretrained(
            WHISPER, torch_dtype=torch.float16).to('cuda').eval()

    def __call__(self, wavs, sr=16000):
        feats = self.proc([w for w in wavs], sampling_rate=sr, return_tensors='pt').input_features
        with torch.inference_mode():
            ids = self.model.generate(feats.to('cuda', torch.float16), language='ru', task='transcribe',
                                      max_new_tokens=160)
        return self.proc.batch_decode(ids, skip_special_tokens=True)


TAIL_PEAK = 0.1     # громче в последних 20 мс — запись оборвана на полуслове


def tail_peak(w, sr):
    return float(np.abs(w[-int(0.02 * sr):]).max()) if len(w) else 0.0


def load16(path, with_tail=False):
    import torchaudio.functional as F
    w, sr = sf.read(path, dtype='float32')
    if w.ndim > 1:
        w = w.mean(axis=1)
    out = F.resample(torch.from_numpy(w), sr, 16000).numpy()
    return (out, tail_peak(w, sr)) if with_tail else out


def verdict(expected, heard, tail):
    j = judge(expected, heard)
    if not j and tail > TAIL_PEAK:
        j = 'обрыв'
    return j


def main():
    args = sys.argv[1:]
    only_voice = args[args.index('--голос') + 1] if '--голос' in args else None
    limit = int(args[args.index('--N') + 1]) if '--N' in args else 0
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'реплики.tsv'), encoding='utf-8'), delimiter='\t')
            if r['голос'] and (not only_voice or r['голос'] == only_voice)]
    import генератор as G
    checked = set()
    if os.path.exists(CHECKED) and '--все' not in args:
        checked = set(open(CHECKED, encoding='utf-8').read().split())
    todo = []
    for r in rows:
        p = os.path.join(DONE, r['голос'], r['ключ'] + '.ogg')
        tag = r['голос'] + '/' + r['ключ']
        if os.path.exists(p) and tag not in checked:
            todo.append((tag, p, G.clean_ru(G.src_text(r)), r))
    if limit:
        todo = todo[:limit]
    print('проверить: %d' % len(todo), flush=True)
    asr = Asr()
    new_file = not os.path.exists(REPORT)
    rep = open(REPORT, 'a', encoding='utf-8', newline='')
    wr = csv.writer(rep, delimiter='\t')
    if new_file:
        wr.writerow(['ключ', 'голос', 'беда', 'распознано', 'ожидалось'])
    ck = open(CHECKED, 'a', encoding='utf-8')
    bad, t0, B = 0, time.time(), 16
    for i in range(0, len(todo), B):
        part = todo[i:i + B]
        loaded = [load16(p, True) for _, p, _, _ in part]
        heard = asr([w for w, _ in loaded])
        for (tag, p, text, r), h, (_, tl) in zip(part, heard, loaded):
            j = verdict(text, h, tl)
            if j:
                bad += 1
                wr.writerow([r['ключ'], r['голос'], j, h.strip(), text])
            ck.write(tag + '\n')
        rep.flush(); ck.flush()
        n = i + len(part)
        if n % 800 < B or n == len(todo):
            sp = (time.time() - t0) / n
            print('%6d / %d  плохих %d (%.1f%%)  %.2f с/шт, осталось ~%.0f мин' %
                  (n, len(todo), bad, 100.0 * bad / n, sp, (len(todo) - n) * sp / 60), flush=True)
    print('готово: проверено %d, плохих %d' % (len(todo), bad))


if __name__ == '__main__':
    main()
