r"""Проба (03.12.2026): RUAccent не ставит «+» перед «ё» (считает её всегда ударной). Anatoly услышал
«Личные счёты» с неверным ударением. Та же фраза без «+» и с «+» перед «ё», по 2 дубля →
Примеры\Прослушка 03.12\Ё — проба. В дубляж не пишет."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402


def main():
    import генератор as G
    import soundfile as sf
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ё — проба')
    os.makedirs(out, exist_ok=True)
    rows = list(O.rows_all())
    pick = [('игра', 'unique_oongka', 'ludvig_boss_0240_npc_01_00027')]
    for word in ('серьёзно', 'вперёд', 'лёгкий'):
        for pack, r in rows:
            if pack == 'игра' and re.search(r'(?i)\b' + word + r'\b', r['текст']) and 8 < len(r['текст']) < 60 \
                    and os.path.exists(O.ogg_path(r['голос'], r['ключ'])):
                pick.append((pack, r['голос'], r['ключ']))
                break
    gen = O.Gen()
    idx = {(p, r['голос'], r['ключ']): r for p, r in rows}
    lst = []
    for n, (pack, v, k) in enumerate(pick, 1):
        r = idx[(pack, v, k)]
        text = gen.text(r)
        base = gen.stressed(text, en[k][1] if k in en else '')
        plus = re.sub(r'([А-Яа-яё]*)(?<!\+)([ёЁ])', lambda m: m.group(0) if '+' in m.group(1) else m.group(1) + '+' + m.group(2), base)
        name = '%d %s' % (n, O.safe(text, 30))
        o = O.decode(O.wem_path(pack, v, k), os.path.join(out, name + ' — оригинал.wav'))
        ow, osr = O.load(o)
        import shutil
        shutil.copy(O.ogg_path(v, k), os.path.join(out, name + ' — сейчас.ogg'))
        gen.stressed = lambda t, e='': t
        for tag, st in (('А без знака', base), ('Б со знаком', plus)):
            for seed in (7, 42):
                for wav, sr, c, s in gen.takes(o, clean_en(en[k][1]) if k in en else '', st,
                                               G.target_seconds(len(ow) / osr, st), [(2.0, seed)]):
                    sf.write(os.path.join(out, '%s — %s, дубль %d.ogg' % (name, tag, 1 if seed == 7 else 2)), wav, sr,
                             format='OGG', subtype='VORBIS')
        del gen.stressed
        lst.append('%d  А: %s\n   Б: %s' % (n, base, plus))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        '«+» — перед ударной гласной. А — как сейчас (перед «ё» знака нет), Б — со знаком перед «ё».\n'
        'Слушай, в каком варианте «ё»-слово звучит правильно.\n\n' + '\n'.join(lst) + '\n')
    O.say('проба ё: %d фраз' % len(pick))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
