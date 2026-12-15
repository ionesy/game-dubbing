r"""Правки ударений Anatoly (прослушка «Ударения», 03.12.2026) → переозвучка затронутых реплик.
Словарь — генератор.py (_WORD_STRESS, «Деменисс» → одно «с», «съем», «головы не сносить», ссылка вплотную к слову).
--выбрать   — реплики, у которых текст для озвучки после правок изменился → дубляж-готово\ударения-ключи.txt
              (ручные замены не трогаем — список отдельно, ударения-ручные.txt).
--убрать    — прежние .ogg в Корзину (Корзина\дубляж-улучшения\ударения\<голос>\), ключи для генератора.
--прослушка — по 1–2 реплики на каждое слово: было / стало / оригинал → Примеры\Прослушка 03.12\Ударения — после правки."""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

KEYS = os.path.join(O.DONE, 'ударения-ключи.txt')
MAN = os.path.join(O.DONE, 'ударения-ручные.txt')
OLD = os.path.join(O.BIN, 'ударения')
WORDS = re.compile(r'(?i)(?<![а-яё])(солумен|пайлун|азериан|пайвел|веллуа|гортхак|мариус|шакату|проклят|кругом|ушк|ноги|трус'
                   r'|деменисс|съ[её]м|головы)')
GLUE = re.compile(r'[А-Яа-яЁёA-Za-z]\{[^{}]*#|#[^{}]*\}[А-Яа-яЁёA-Za-z]')


def word_of(stressed_new, stressed_old):
    """Какое слово изменилось (для прослушки)."""
    a, b = re.findall(r'[\w+]+', stressed_new), re.findall(r'[\w+]+', stressed_old)
    for x, y in zip(a, b):
        if x != y:
            return x.replace('+', '').lower()
    return 'склейка'


def choose():
    import генератор as G
    from ruaccent import RUAccent
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    fem = G.female_voices()
    man = O.manual_set()

    def old_fix(src, st):
        st = G._fix_vse(src, st)
        for pat, rep in G._STRESS_FIX:
            st = pat.sub(rep, st)
        return st

    out, manual, n = [], [], 0
    for pack, r in O.rows_all():
        src = G.src_text(r)
        if not (WORDS.search(src) or GLUE.search(src)):
            continue
        n += 1
        text = G.ru_text(r, fem)
        if not any(c.isalpha() for c in text):
            continue
        raw = acc.process_all(text)
        new, old = G.fix_vse(text, raw), old_fix(text, raw)
        if new == old and not GLUE.search(src):
            continue
        rec = (pack, r['голос'], r['ключ'], word_of(new, old) if new != old else 'склейка', new)
        (manual if (r['голос'], r['ключ']) in man else out).append(rec)
    for path, lst in ((KEYS, out), (MAN, manual)):
        with open(path, 'w', encoding='utf-8') as f:
            for rec in lst:
                f.write('\t'.join(rec) + '\n')
    from collections import Counter
    c = Counter(re.sub(r'(а|у|е|ом|ой|ы|и|ах|ов|ами|ам)$', '', w) for *_, w, _ in out)
    O.say('кандидатов %d; меняется %d (ручных отложено %d)' % (n, len(out), len(manual)))
    O.say(', '.join('%s %d' % kv for kv in c.most_common()))


def recs():
    return [ln.rstrip('\n').split('\t') for ln in open(KEYS, encoding='utf-8') if ln.strip()]


def take_out():
    n = 0
    for pack, v, k, w, st in recs():
        src = O.ogg_path(v, k)
        if os.path.exists(src):
            dst = os.path.join(OLD, v, k + '.ogg')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
            n += 1
    with open(os.path.join(O.BIN, 'ударения-ключи.txt'), 'w', encoding='utf-8') as f:
        f.write(','.join(sorted({r[2] for r in recs()})))
    O.say('убрано прежних: %d' % n)


def listen():
    import random
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ударения — после правки')
    os.makedirs(out, exist_ok=True)
    by = {}
    for rec in recs():
        if os.path.exists(O.ogg_path(rec[1], rec[2])) and os.path.exists(os.path.join(OLD, rec[1], rec[2] + '.ogg')):
            by.setdefault(rec[3], []).append(rec)
    random.seed(4)
    lst, i = [], 0
    for w in sorted(by):
        for pack, v, k, _, st in random.sample(by[w], min(2 if w.startswith(('демен', 'солум', 'пайл')) else 1, len(by[w]))):
            i += 1
            base = '%02d %s — %s' % (i, w, O.safe(st.replace('+', ''), 34))
            O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
            shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
            shutil.copy(os.path.join(OLD, v, k + '.ogg'), os.path.join(out, base + ' — было.ogg'))
            lst.append('%02d  %-14s %s' % (i, w, st))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        '«+» стоит перед ударной гласной. Послушай «стало».\n\n' + '\n'.join(lst) + '\n')
    miss = sum(1 for r in recs() if not os.path.exists(O.ogg_path(r[1], r[2])))
    O.say('прослушка: %d; без звука: %d' % (i, miss))


VARS = [   # разметка верная, а звучит не так (Anatoly: 8, 9, 10, «Умбра») — варианты на выбор
    ('questdialog_main_01626', 'nhm_adult_soldier_7', 'Уничт+ожить Ч+ёрных Медв+едей!'),
    ('intro_0360_dlc_npc_00_00012', 'unique_russo', 'Ч+ёртовы Медв+еди...'),
    ('memory_alustin_journal_0029_npc_00_00005', 'unique_alustin', 'Неуж+ели +Умбра...?'),
    ('aidialogstringinfo_battlestart_graymane_44297', 'nhm_adult_soldier_4', 'Узр+ите вел+ичие +Умбры!'),
    # «после правки» 05: «ни за что» прозвучало неверно (Anatoly, 03.12.2026)
    ('questdialog_pywel_delesyia_01875', 'nom_adult_5', 'М+ы ни за чт+о не сдад+им Г+ортхак +этим тв+арям!'),
    # «поправка» 03 и 07: разметка верная, а звучит не так (Anatoly, 03.12.2026)
    ('questdialog_contents_00844', 'nhm_old_citizen_2', '+Эта земл+я пр+оклята. По+этому зд+есь и появ+ился чёрный л+ев.'),
    ('questdialog_pywel_pailune_00588', 'nhm_adult_soldier_1',
     'Р+ади своб+одного Пайл+уна я гот+ов пром+ёрзнуть до к+остей хоть т+ысячу р+аз.'),
]
OLD2 = os.path.join(O.BIN, 'ударения-2')     # версии, заменённые второй поправкой
KEYS2 = os.path.join(O.BIN, 'ударения-2-ключи.txt')
FIX2 = os.path.join(O.DONE, 'ударения-2.txt')   # голос, ключ, что сделано, разметка


def put_variants(picks):
    """«1Б 2А …» — выбранный вариант на место реплики, прежний звук в Корзину."""
    d = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ударения — варианты')
    for p in picks:
        j, letter = int(p[:-1]), p[-1].upper()
        k, v, st = VARS[j - 1]
        f = [x for x in os.listdir(d) if x.startswith('%d ' % j) and (' вариант %s' % letter) in x]
        assert len(f) == 1, (p, f)
        cur = O.ogg_path(v, k)
        if os.path.exists(cur):
            os.makedirs(os.path.join(OLD2, v), exist_ok=True)
            os.replace(cur, os.path.join(OLD2, v, k + '.ogg'))
        shutil.copy(os.path.join(d, f[0]), cur)
        O.say('поставлен %s: %s' % (p, st.replace('+', '')))


def second_fix():
    """Вторая поправка словаря: где разметка вернулась к прежней — возвращаем прежний звук
    (Anatoly: «было правильно»), где стала новой — убираем звук в Корзину и ключ на переозвучку."""
    import генератор as G
    from ruaccent import RUAccent
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    fem = G.female_voices()
    rows = {(r['голос'], r['ключ']): r for pack, r in O.rows_all()}
    skip = {(v, k) for k, v, _ in VARS}
    old_rows = recs()
    back, redo, out = 0, [], []
    for i, (pack, v, k, w, st) in enumerate(old_rows):
        if (v, k) in skip:
            continue
        text = G.ru_text(rows[(v, k)], fem)
        raw = acc.process_all(text)
        new = G.fix_vse(text, raw)
        if new == st:
            continue
        old = G._fix_vse(text, raw)
        for pat, rep in G._STRESS_FIX:
            old = pat.sub(rep, old)
        cur, prev = O.ogg_path(v, k), os.path.join(OLD, v, k + '.ogg')
        os.makedirs(os.path.join(OLD2, v), exist_ok=True)
        if os.path.exists(cur):
            os.replace(cur, os.path.join(OLD2, v, k + '.ogg'))
        if new == old and os.path.exists(prev):
            shutil.copy(prev, cur)
            back += 1
            what = 'вернул прежний'
        else:
            redo.append(k)
            what = 'переозвучка'
        out.append('\t'.join((pack, v, k, w, what, new)))
        old_rows[i] = [pack, v, k, w, new]
    with open(FIX2, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    with open(KEYS2, 'w', encoding='utf-8') as f:
        f.write(','.join(sorted(set(redo))))
    with open(KEYS, 'w', encoding='utf-8') as f:
        for rec in old_rows:
            f.write('\t'.join(rec) + '\n')
    O.say('поправка: вернул прежний звук %d, на переозвучку %d' % (back, len(redo)))


def listen2():
    """Прослушка второй поправки: всё, что переозвучено (стало + оригинал), и по 1 из возвращённых."""
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ударения — поправка')
    os.makedirs(out, exist_ok=True)
    recs2 = [ln.rstrip('\n').split('\t') for ln in open(FIX2, encoding='utf-8') if ln.strip()]
    lst, seen, i = [], set(), 0
    for pack, v, k, w, what, st in recs2:
        if what != 'переозвучка' and w in seen:
            continue
        seen.add(w)
        if not os.path.exists(O.ogg_path(v, k)):
            continue
        i += 1
        base = '%02d %s — %s' % (i, w, O.safe(st.replace('+', ''), 34))
        O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
        shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
        lst.append('%02d  %-12s %-15s %s' % (i, w, what, st))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        '«+» стоит перед ударной гласной. «вернул прежний» — звук до правок (ты сказал, было правильно).\n\n'
        + '\n'.join(lst) + '\n')
    miss = sum(1 for r in recs2 if not os.path.exists(O.ogg_path(r[1], r[2])))
    O.say('прослушка поправки: %d; без звука: %d' % (i, miss))


def variants(n=4, only=None):
    """По n чистых дублей (без «металла» по DNSMOS) → Примеры\\Прослушка 03.12\\Ударения — варианты.
    Короткий крик F5 не успевает договорить («обрыв») — пробуем и длину ×1.3.
    Голос, у которого все дубли ниже порога sig 2.9, — берём лучшие по sig (пометка в имени)."""
    import генератор as G
    import soundfile as sf
    sys.path.insert(0, os.path.join(O.ROOT, 'инструменты', 'dnsmos'))
    import dnsmos as M
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = load_lines('0020')
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ударения — варианты')
    os.makedirs(out, exist_ok=True)
    gen = O.Gen()
    gen.stressed = lambda t: t           # разметку даём сами
    rows = {(r['голос'], r['ключ']): r for pack, r in O.rows_all() if pack == 'игра'}
    for j, (k, v, st) in enumerate(VARS, 1):
        if only and j not in only:
            continue
        o = O.decode(O.wem_path('игра', v, k), os.path.join(out, '%d %s — оригинал.wav' % (j, O.safe(st.replace('+', ''), 30))))
        ow, osr = O.load(o)
        if os.path.exists(O.ogg_path(v, k)):
            shutil.copy(O.ogg_path(v, k), o.replace('оригинал.wav', 'сейчас.ogg'))
        plain = st.replace('+', '')
        for old in [f for f in os.listdir(out) if f.startswith('%d ' % j) and ' вариант ' in f]:
            os.remove(os.path.join(out, old))
        sec = G.target_seconds(len(ow) / osr, st)
        good, low = [], []
        for cfg, seed in [(2.0, 7), (2.0, 42), (3.0, 7), (2.0, 2024), (3.0, 42), (2.0, 123), (3.0, 2024), (2.0, 5),
                          (3.0, 123), (2.0, 77), (2.0, 9), (3.0, 9), (2.0, 300), (3.0, 300)]:
            if len(good) >= n:
                break
            for mul in (1.0, 1.3):
                for wav, sr, c, s in gen.takes(o, clean_en(en[k][1]) if k in en else '', st, sec * mul, [(cfg, seed)]):
                    if gen.heard_ok(plain, wav, sr):
                        continue
                    sig = M.score_wave(wav, sr)['sig']
                    (good if sig >= 2.9 else low).append((sig, wav, sr))
                if len(good) >= n:
                    break
        pick = good[:n] + sorted(low, key=lambda x: -x[0])[:max(0, n - len(good))]
        for i, (sig, wav, sr) in enumerate(pick):
            sf.write(o.replace('оригинал.wav', 'вариант %s%s.ogg' % ('АБВГД'[i], '' if sig >= 2.9 else ' (оценка ниже)')),
                     wav, sr, format='OGG', subtype='VORBIS')
        O.say('варианты %d: %s — чистых %d, ниже порога %d' % (j, plain, len(good), len(pick) - min(len(good), n)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--выбрать' in sys.argv:
        choose()
    elif '--убрать' in sys.argv:
        take_out()
    elif '--прослушка' in sys.argv:
        listen()
    elif '--поставить' in sys.argv:
        put_variants(sys.argv[2:])
    elif '--поправка' in sys.argv:
        second_fix()
    elif '--прослушка2' in sys.argv:
        listen2()
    elif '--варианты' in sys.argv:
        variants(only={int(a) for a in sys.argv[2:] if a.isdigit()} or None)
