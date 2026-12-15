# -*- coding: utf-8 -*-
"""Проба: синтовые детские голоса (10.12.2026). Anatoly: мальчик nhm_child_citizen_2 («Давай в „Камень, ножницы,
бумага“!», город Эрнанд) звучит синтово — заменить донором другого ребёнка; скан_детских.py нашёл ещё троих.
У каждой реплики: 1 английский оригинал, 2 сейчас, 3–5 варианты доноров. В игру не пишет."""
import os, random, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import генератор as G
import soundfile as sf
from образцы_голосов import decode
from проба_правок import Pack

OUT = os.path.join(G.ROOT, 'Примеры', 'Прослушка 10.12', 'Детские голоса')
GIRL36 = 'реплика:nhw_child_citizen_2/aidialogstringinfo_affinity_low_52037'
BOYS = [('A мальчик 3', 'голос:nhm_child_citizen_3'), ('B мальчик 4', 'голос:nhm_child_citizen_4'), ('C свой мягче', 'низкая')]
GIRLS = [('A девочка 36', GIRL36), ('B девочка 1', 'голос:nhw_child_citizen_1'), ('C свой мягче', 'низкая')]
VOICES = [('01 Мальчик-горожанин 2 (из видео)', 'nhm_child_citizen_2', BOYS, ['cd_minigame_rockpapersci_base_npc_00016']),
          ('02 Девочка-горожанка 3', 'nhw_child_citizen_3', GIRLS, []),
          ('03 Мальчик-нищий 3', 'nhm_child_beggar_3', BOYS, []),
          ('04 Мальчик-нищий 1', 'nhm_child_beggar_1', BOYS, [])]
PER = 3


def bar(pct, detail, eta=''):
    print('ШКАЛА %.1f|%s|%s' % (pct, detail, eta), flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    bar(0, 'загружаю модели')
    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent(); acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load(); asr = P.Asr(); pk = Pack(False)
    female = G.female_voices()
    rnd = random.Random(1012)
    total = sum(PER * len(d) for _, _, d, _ in VOICES); done = 0; t0 = time.time()
    rep = ['Синтовые детские голоса — проба 10.12.2026.', 'У каждой реплики: 1 английский оригинал, 2 сейчас, 3–5 другие доноры.', '']
    for title, v, donors, must in VOICES:
        rows = [r for r in pk.by_voice[v] if len(r['текст']) > 25]
        keys = must + [r['ключ'] for r in rnd.sample(rows, PER) if r['ключ'] not in must]
        keys = keys[:PER]
        kit = G.Kit(v, pk.by_voice[v], pk.en, pk.by_stem)
        rd = os.path.join(G.REFS, v)
        persona = (os.path.join(rd, 'ref.wav'), open(os.path.join(rd, 'ref.txt'), encoding='utf-8').read().strip())
        ds = [(tag, G.donor_ref(spec, pk.en, pk.by_stem, kit)) for tag, spec in donors]
        rep.append(title + '  (' + v + ')')
        for n, key in enumerate(keys, 1):
            r = next(x for x in pk.by_voice[v] if x['ключ'] == key)
            e = pk.by_stem[(v + '_' + key).lower()]
            base = os.path.join(OUT, '%s — %d' % (title, n))
            decode(e, base + ' — 1 английский оригинал.wav')
            old = os.path.join(G.DONE, v, key + '.ogg')
            if os.path.exists(old): shutil.copyfile(old, base + ' — 2 сейчас.ogg')
            text = G.ru_text(r, female)
            stressed = G.fix_vse(text, acc.process_all(text), pk.en[key][1] if key in pk.en else '')
            rep.append('  %d: %s' % (n, text))
            for k, (tag, d) in enumerate(ds):
                wav, sr, why = G.dub_line(tts, asr, kit, persona, e, key, pk.en, text, stressed, d)
                sf.write(base + ' — %d %s.ogg' % (k + 3, tag), wav, sr, format='OGG', subtype='VORBIS')
                done += 1
                left = (time.time() - t0) / done * (total - done) / 60
                bar(100.0 * done / total, '%s, %s' % (title[:2], tag), '~%.0f мин' % left if left >= 1 else '')
        rep.append('')
    open(os.path.join(OUT, 'список.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
    print('=== готово', flush=True)


if __name__ == '__main__':
    main()
