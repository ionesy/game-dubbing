# -*- coding: utf-8 -*-
"""Точная проверка «английского начала» (20.11.2026).

is_english() из проверка_англ ловит любую латиницу, а Whisper без подсказки языка
часто пишет русскую речь латиницей («Сдохни!» → «Zdochni!»). Здесь:
1) вероятность языка первой половины записи по самому Whisper (en против ru);
2) сходство латиницы с транслитом русского текста — если похоже, это русская речь.
Английским считаем, только если p(en) заметно выше p(ru) и транслит не похож.
"""
import difflib
import re

import torch

TR = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
              ['a', 'b', 'v', 'g', 'd', 'e', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r',
               's', 't', 'u', 'f', 'h', 'ts', 'ch', 'sh', 'sch', '', 'y', '', 'e', 'yu', 'ya']))


def skel(t):
    """Грубый «скелет» звучания: латиница без гласных-разночтений и удвоений."""
    t = t.lower()
    t = ''.join(TR.get(c, c) for c in t)
    t = re.sub(r'[^a-z]', '', t)
    for a, b in (('w', 'v'), ('j', 'y'), ('ck', 'k'), ('c', 'k'), ('q', 'k'), ('x', 'ks'), ('kh', 'h'),
                 ('cz', 'ch'), ('sz', 'sh'), ('zh', 'j'), ('ph', 'f'), ('th', 't'), ('dz', 'z'), ('ł', 'l')):
        t = t.replace(a, b)
    t = re.sub(r'[aeiouy]+', 'a', t)
    return re.sub(r'(.)\1+', r'\1', t)


def translit_sim(heard, ru_text):
    h, r = skel(heard), skel(ru_text)
    if not h or not r:
        return 0.0
    # латиница — обычно первая половина записи: сравниваем с началом текста той же длины
    r = r[:max(len(h) + 2, 3)]
    return difflib.SequenceMatcher(None, h, r, autojunk=False).ratio()


def lang_probs(asr, halves):
    """p(en), p(ru) для каждой записи — по первому токену декодера Whisper."""
    tok = asr.proc.tokenizer
    sot = tok.convert_tokens_to_ids('<|startoftranscript|>')
    from transformers.models.whisper.tokenization_whisper import LANGUAGES
    langs = ['<|%s|>' % c for c in LANGUAGES]
    ids = tok.convert_tokens_to_ids(langs)
    en, ru = langs.index('<|en|>'), langs.index('<|ru|>')
    f = asr.proc(halves, sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
    dec = torch.full((len(halves), 1), sot, device='cuda')
    with torch.inference_mode():
        logits = asr.model(input_features=f, decoder_input_ids=dec).logits[:, -1, :]
    p = torch.softmax(logits[:, ids].float(), dim=-1).cpu().numpy()
    return [(float(x[en]), float(x[ru])) for x in p]


def english_start(asr, waves, ru_texts, heard=None):
    """Список (англ?, p_en, p_ru, сходство транслита, распознано)."""
    from проверка_англ import first_half_text, is_english
    halves = [w[:max(len(w) // 2, 16000)] for w in waves]
    heard = heard or first_half_text(asr, waves)
    out = []
    for (pe, pr), h, t in zip(lang_probs(asr, halves), heard, ru_texts):
        s = translit_sim(h, t)
        eng = is_english(h) and pe > max(pr * 2, 0.3) and s < 0.6
        out.append((eng, pe, pr, s, h))
    return out
