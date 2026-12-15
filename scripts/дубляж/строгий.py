# -*- coding: utf-8 -*-
"""Строгий подбор дубля (DUB_STRICT=1, 12.12.2026) — по итогам большой проверки и прослушки Anatoly.

1. Текст образца — то, что реально сказано в оригинале (Whisper по-английски, англ-звук.tsv), если субтитр
   с ним не совпадает: из-за чужого текста образца F5 проговаривал английский и нёс чушь (папки 02–06).
2. Каждый дубль меряется так же, как в большой проверке, против обычного для этого голоса:
   английский в начале, высота к оригиналу, тембр к оригиналу, металл (DNSMOS), долгая пауза внутри, темп.
3. Из чистых дублей берётся тот, чья мелодия и тембр ближе к оригиналу; громкость подтягивается к обычной
   для голоса разнице с оригиналом.
"""
import collections
import difflib
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402

TAKES = int(os.environ.get('DUB_STRICT_TAKES', '4'))     # столько чистых дублей сравниваем
EXTRA_SEEDS = (5, 77, 9, 300, 11, 555, 1001, 2025)


def _norm_en(s):
    s = re.sub(r'[^a-z0-9]', '', s.lower())
    return re.sub(r'(.)\1+', r'\1', s)


class Strict:
    def __init__(self):
        import torch
        from transformers import AutoFeatureExtractor, WavLMForXVector
        sys.path.insert(0, os.path.join(ROOT, 'инструменты', 'dnsmos'))
        import dnsmos
        self.torch, self.dnsmos = torch, dnsmos
        self.fx = AutoFeatureExtractor.from_pretrained('microsoft/wavlm-base-plus-sv')
        self.sv = WavLMForXVector.from_pretrained('microsoft/wavlm-base-plus-sv').to('cuda').eval()
        self.heard = {}
        src = os.environ.get('DUB_EN_HEARD') or B.EN_HEARD     # для пробы — свой файл
        if os.path.exists(src):
            for r in B.read_tsv(src):
                if r['слышно'] and not r['ошибка']:
                    self.heard[(r['голос'], r['ключ'])] = r['слышно']
        self._norms()
        self.lang = None

    # ---------- нормы голоса по большой проверке
    def _norms(self):
        snd = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.SOUND) if not r.get('ошибка')}
        gpu = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.GPU) if not r.get('ошибка')}
        by = collections.defaultdict(lambda: collections.defaultdict(list))
        f = B._f
        for t, s in snd.items():
            a, b = f(s['f0']), f(s['f0_ориг'])
            if a and b and 70 <= a <= 500 and 70 <= b <= 500:
                by[t[0]]['pr'].append(math.log2(a / b))
            if f(s['dnsmos_sig']) and (f(s['длина']) or 0) >= 1.5:
                by[t[0]]['sig'].append(f(s['dnsmos_sig']))
            if f(s['громкость']) is not None and f(s['громкость_ориг']) is not None:
                by[t[0]]['dl'].append(f(s['громкость']) - f(s['громкость_ориг']))
        for t, g in gpu.items():
            if f(g['тембр_к_ориг']) is not None:
                by[t[0]]['tim'].append(f(g['тембр_к_ориг']))
        self.norm = {v: {k: (float(np.median(x)) if len(x) >= 8 else None) for k, x in d.items()}
                     for v, d in by.items()}

    # ---------- текст образца
    def ref_text(self, v, key, subtitle):
        """Что сказано в оригинале, если субтитр с этим расходится; иначе субтитр."""
        h = self.heard.get((v, key))
        if not h or not re.search(r'[A-Za-z]', h):
            return subtitle, False
        if difflib.SequenceMatcher(None, _norm_en(subtitle), _norm_en(h)).ratio() >= 0.85:
            return subtitle, False
        return h, True

    # ---------- замеры
    def xvec(self, waves):
        inp = self.fx([x[:16000 * 12] for x in waves], sampling_rate=16000, return_tensors='pt', padding=True)
        with self.torch.inference_mode():
            e = self.sv(**{k: t.to('cuda') for k, t in inp.items()}).embeddings
        return self.torch.nn.functional.normalize(e, dim=-1).cpu().numpy()

    def p_en(self, asr, w16):
        torch = self.torch
        if self.lang is None:
            tok = asr.proc.tokenizer
            ids = [i for t, i in tok.get_vocab().items() if len(t) <= 9 and t.startswith('<|') and t.endswith('|>')
                   and t[2:-2].isalpha() and t[2:-2].islower() and len(t[2:-2]) <= 3]
            self.lang = (tok.convert_tokens_to_ids('<|startoftranscript|>'), ids,
                         ids.index(tok.convert_tokens_to_ids('<|en|>')))
        sot, ids, pos = self.lang
        head = w16[:min(24000, max(len(w16) // 2, 8000))]
        fh = asr.proc([head], sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
        with torch.inference_mode():
            dec = asr.model(input_features=fh, decoder_input_ids=torch.full((1, 1), sot, device='cuda'))
        return float(torch.softmax(dec.logits[0, -1, ids].float(), dim=-1)[pos])

    def orig_info(self, orig16):
        f0, _ = B._f0(orig16) if orig16 is not None else (None, None)
        loud = B._speech_stats(orig16)[0] if orig16 is not None else None
        xv = self.xvec([orig16])[0] if orig16 is not None and len(orig16) > 8000 else None
        return {'f0': f0, 'loud': loud, 'xv': xv}

    def judge(self, asr, v, text, w16, oi):
        """(штраф, заметка, похожесть тембра) — штраф 0 = чистый дубль."""
        nm = self.norm.get(v, {})
        pen, why = 0.0, []
        dur = len(w16) / 16000
        pe = self.p_en(asr, w16)
        words = re.findall(r'[а-яё]+(?:-[а-яё]+)?', text.lower())
        if pe > 0.5 and not (words and words[0] in B._EN_OK):
            pen += 1.0
            why.append('англ %.2f' % pe)
        f0, _ = B._f0(w16)
        if f0 and oi['f0'] and 70 <= f0 <= 500 and 70 <= oi['f0'] <= 500 and nm.get('pr') is not None:
            d = math.log2(f0 / oi['f0']) - nm['pr']
            if abs(d) > 0.5:
                pen += 0.6
                why.append('высота ×%.2f' % (f0 / oi['f0']))
        sim = None
        if oi['xv'] is not None and len(w16) > 8000:
            sim = float((self.xvec([w16])[0] * oi['xv']).sum())
            if dur >= 1.5 and nm.get('tim') is not None and sim < nm['tim'] - 0.12:
                pen += 0.8
                why.append('тембр %.2f' % sim)
        if dur >= 1.5 and nm.get('sig') is not None:
            sg = (self.dnsmos.score_wave(w16, 16000) or {}).get('sig')
            if sg and sg < nm['sig'] - 0.5:
                pen += 0.6
                why.append('металл %.2f' % sg)
        loud, lead, gap = B._speech_stats(w16)
        if gap > 0.9 and '...' not in text and '…' not in text and '—' not in text:
            pen += 0.6
            why.append('пауза %.1f' % gap)
        letters = sum(c.isalpha() for c in text)
        if dur > 1.2 and letters / max(dur - lead, 0.3) > 17:
            pen += 0.4
            why.append('тараторит')
        return pen, ' '.join(why), sim

    def gain(self, v, w, w16, oi):
        """Громкость к обычной для голоса разнице с оригиналом (если ушла больше чем на 4 дБ)."""
        dl = self.norm.get(v, {}).get('dl')
        if dl is None or oi['loud'] is None:
            return w, ''
        d = B._speech_stats(w16)[0] - oi['loud']
        if abs(d - dl) <= 4:
            return w, ''
        k = 10 ** ((dl - d) / 20)
        out = w * k
        pk = float(np.abs(out).max()) if len(out) else 0
        if pk > 0.97:
            out = out * (0.97 / pk)
        return out.astype('float32'), ' громкость %+.0f дБ' % (20 * math.log10(max(float(np.abs(out).max()), 1e-6)
                                                                              / max(float(np.abs(w).max()), 1e-6)))
