# -*- coding: utf-8 -*-
"""Обрезка английского начала у готового дубля — без переозвучки, голос не меняется (12.12.2026).

Anatoly: «нужно было просто убрать английское начало», переозвучка меняла тембр. F5 иногда проговаривает
кусок английского образца перед русской фразой; обычно между ними пауза. Ищем паузы в первых 3 с,
пробуем отрезать всё до конца паузы и принимаем первый вариант, где Whisper слышит весь русский текст
и в начале уже не английский.

  python обрезка_англ.py <список голос/ключ> <папка-вывода> [--на-место]
Без --на-место пишет обрезанные файлы в папку-вывода (для прослушки); с ним — заменяет в дубляж-готово,
старый файл кладёт в Корзину с меткой .англ-начало.ogg.
"""
import csv
import os
import shutil
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402
import проверка as P              # noqa: E402

TRASH = os.path.join(r'D:\Claude\Корзина', 'англ-начало')


def gaps(w16):
    """Паузы (начало, конец) в секундах в первых 3 с речи: кадры 20 мс тише пика на 35 дБ, не короче 0,1 с."""
    hop = 320
    n = min(len(w16) // hop, 200)
    fr = w16[:n * hop].reshape(n, hop)
    rms = np.sqrt((fr ** 2).mean(1) + 1e-12)
    on = rms > rms.max() * 10 ** (-35 / 20)
    idx = np.where(on)[0]
    if not len(idx):
        return []
    out, start = [], None
    for i in range(idx[0], n):
        if not on[i] and start is None:
            start = i
        elif on[i] and start is not None:
            if i - start >= 5:
                out.append((start * 0.02, i * 0.02))
            start = None
    return out


class Lang:
    def __init__(self, asr):
        import torch
        self.torch, self.asr = torch, asr
        tok = asr.proc.tokenizer
        self.ids = [i for t, i in tok.get_vocab().items() if len(t) <= 9 and t.startswith('<|') and t.endswith('|>')
                    and t[2:-2].isalpha() and t[2:-2].islower() and len(t[2:-2]) <= 3]
        self.sot = tok.convert_tokens_to_ids('<|startoftranscript|>')
        self.pos = self.ids.index(tok.convert_tokens_to_ids('<|en|>'))

    def p_en(self, w16):
        torch = self.torch
        head = w16[:min(24000, max(len(w16) // 2, 8000))]
        f = self.asr.proc([head], sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
        with torch.inference_mode():
            d = self.asr.model(input_features=f, decoder_input_ids=torch.full((1, 1), self.sot, device='cuda'))
        return float(torch.softmax(d.logits[0, -1, self.ids].float(), dim=-1)[self.pos])


def _words(s):
    import re
    return [w for w in re.findall(r'[а-яa-z]+', s.lower().replace('ё', 'е')) if len(w) >= 2]


def first_word_kept(text, heard):
    """Первое слово текста слышно в начале обрезанного (verdict прощал пропуск: отрезались «Главное», «Котёл!»,
    «Беги!» — Anatoly, прослушка 07, 09, 16, 12.12.2026)."""
    import difflib
    t, h = _words(text), _words(heard)
    if not t:
        return True
    # слов не меньше, чем в тексте, и начало из трёх слов совпадает: «Котёл! О, древний котёл!», «Беги! Беги…»
    # проходили проверку первого слова за счёт повтора дальше (09, 16)
    if len(h) < len(t):
        return False
    return difflib.SequenceMatcher(None, ' '.join(t[:3]), ' '.join(h[:3])).ratio() >= 0.75


def try_cut(asr, lang, text, path):
    """(обрезанный звук, sr, сколько отрезано с) или (None, None, причина)."""
    raw, sr = sf.read(path, dtype='float32', always_2d=True)
    w16 = P.load16(path)
    for a, b in gaps(w16):
        if a > 2.5:
            break
        cut = max(b - 0.06, a)
        part = raw[int(cut * sr):]
        if len(part) < sr * 0.4:
            break
        part = part.copy()
        fade = int(0.01 * sr)
        part[:fade] *= np.linspace(0, 1, fade)[:, None]
        tmp = os.path.join(B.TMP, 'cut.wav')
        os.makedirs(B.TMP, exist_ok=True)
        sf.write(tmp, part, sr)
        c16, tail = P.load16(tmp, True)
        heard = asr([c16])[0].strip()
        if P.verdict(text, heard, tail) or not first_word_kept(text, heard):
            continue
        pe = lang.p_en(c16)
        if pe < 0.5:
            return part, sr, cut
    return None, None, 'не нашлось паузы, после которой чистый русский'


def main():
    items = [l.strip().split('/', 1) for l in open(sys.argv[1], encoding='utf-8') if '/' in l]
    out_dir = sys.argv[2]
    in_place = '--на-место' in sys.argv
    info = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    asr = P.Asr()
    lang = Lang(asr)
    os.makedirs(out_dir, exist_ok=True)
    log = open(os.path.join(out_dir, 'обрезка.tsv'), 'a', encoding='utf-8', newline='')
    wr = csv.writer(log, delimiter='\t')
    ok = 0
    for i, (v, k) in enumerate(items, 1):
        src = os.path.join(B.DONE, v, k + '.ogg')
        part, sr, cut = try_cut(asr, lang, info[(v, k)]['текст'], src)
        if part is None:
            wr.writerow([v, k, '', cut])
            continue
        ok += 1
        wr.writerow([v, k, '%.2f' % cut, ''])
        if in_place:
            os.makedirs(os.path.join(TRASH, v), exist_ok=True)
            shutil.copyfile(src, os.path.join(TRASH, v, k + '.англ-начало.ogg'))
            sf.write(src + '.part', part, sr, format='OGG', subtype='VORBIS')
            os.replace(src + '.part', src)
        else:
            sf.write(os.path.join(out_dir, '%s__%s.ogg' % (v, k)), part, sr, format='OGG', subtype='VORBIS')
        print('ШКАЛА %.1f|обрезка английского начала: %d из %d|' % (100 * i / len(items), i, len(items)), flush=True)
    log.close()
    print('обрезано %d из %d' % (ok, len(items)), flush=True)


if __name__ == '__main__':
    main()
