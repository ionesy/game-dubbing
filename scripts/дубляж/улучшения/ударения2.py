r"""Вторая волна ударений (03.12.2026, Anatoly: «Все на взводе» звучит «всё», «Личные счёты» — «личнЫе»).
Новое в генераторе: все_всё.py (все/всё по контексту и английскому), омографы.py (приказы «останов+ите!»,
«л+ичные», «дв+ери», «ж+ара»…).
--выбрать   — реплики, где разметка после правил отличается от прежней → дубляж-готово\ударения2-ключи.txt
              (ручные замены — отдельно, ударения2-ручные.txt, не трогаем).
--убрать    — прежние .ogg в Корзину (Корзина\дубляж-улучшения\ударения2\<голос>\), ключи для генератора.
--прослушка — по 1–2 реплики на слово: было / стало / оригинал → Примеры\Прослушка 03.12\Ударения 2."""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

KEYS = os.path.join(O.DONE, 'ударения2-ключи.txt')
MAN = os.path.join(O.DONE, 'ударения2-ручные.txt')
OLD = os.path.join(O.BIN, 'ударения2')


def words_of_rules():
    import омографы as H
    return set(H.IMPER) | set(H.ALWAYS) | {'двери', 'руки', 'жара', 'свиньи', 'горе', 'потом', 'должно', 'все', 'кому'}


def norm(s):
    """Для сравнения: строчные, «+» в словах с одной гласной не важен (вс+е = все)."""
    def one(m):
        w = m.group(0)
        return w.replace('+', '') if len(re.findall(r'[аеёиоуыэюяАЕЁИОУЫЭЮЯ]', w)) <= 1 else w
    return re.sub(r'[\w+]+', one, s).lower()


def diff_word(a, b):
    a, b = norm(a), norm(b)
    for x, y in zip(re.findall(r'[\w+]+', a), re.findall(r'[\w+]+', b)):
        if x != y:
            return x.replace('+', '').lower()
    return '?'


def choose():
    import генератор as G
    from ruaccent import RUAccent
    from сопоставить import load_lines
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    fem = G.female_voices()
    man = O.manual_set()
    want = words_of_rules()
    # прошлый список (запуск остановлен 03.12 16:55): не озвученные ещё — оставляем; уже переозвученные
    # по нему — не трогаем, если разметка не изменилась (их прежняя версия уже в Корзине)
    prev = {(r[1], r[2]): r[4] for r in recs()} if os.path.exists(KEYS) else {}
    out, manual, raw_c, n = [], [], {}, 0
    rows = list(O.rows_all())
    for i, (pack, r) in enumerate(rows):
        v, k = r['голос'], r['ключ']
        pending = (v, k) in prev and not os.path.exists(O.ogg_path(v, k))
        if not os.path.exists(O.ogg_path(v, k)) and not pending:
            continue
        text = G.ru_text(r, fem)
        if '?' in text and not pending:
            continue        # вопросы — отдельно, вместе с вопросительной интонацией (Anatoly, 03.12.2026)
        if not (set(re.findall(r'\w+', text.lower())) & want or 'ё' in text.lower() or pending):
            continue
        n += 1
        if n % 500 == 0:
            O.progress(i, len(rows), 'выбор реплик')
        if text not in raw_c:
            raw_c[text] = acc.process_all(text)
        raw = raw_c[text]
        old = G.fix_stress(G._fix_vse(text, raw))
        new = G.fix_vse(text, raw, en[k][1] if k in en else '')
        if not pending and (norm(old) == norm(new) or ((v, k) in prev and norm(prev[(v, k)]) == norm(new))):
            continue
        rec = (pack, v, k, diff_word(old, new), new)
        (manual if (v, k) in man else out).append(rec)
    for path, lst in ((KEYS, out), (MAN, manual)):
        with open(path, 'w', encoding='utf-8') as f:
            for rec in lst:
                f.write('\t'.join(rec) + '\n')
    from collections import Counter
    c = Counter(w for *_, w, _ in out)
    O.say('проверено %d; меняется %d (ручных отложено %d)' % (n, len(out), len(manual)))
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
            if os.path.exists(dst):     # прежняя версия уже в Корзине (повторный запуск) — её не затираем
                dst = os.path.join(OLD, v, k + '.промежуточный.ogg')
            os.replace(src, dst)
            n += 1
    with open(os.path.join(O.BIN, 'ударения2-ключи.txt'), 'w', encoding='utf-8') as f:
        f.write(','.join(sorted({r[2] for r in recs()})))
    O.say('убрано прежних: %d' % n)


def listen():
    import random
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Ударения 2')
    os.makedirs(out, exist_ok=True)
    by = {}
    for rec in recs():
        if os.path.exists(O.ogg_path(rec[1], rec[2])) and os.path.exists(os.path.join(OLD, rec[1], rec[2] + '.ogg')):
            by.setdefault(rec[3], []).append(rec)
    random.seed(7)
    lst, i = [], 0
    for w in sorted(by, key=lambda x: -len(by[x])):
        for pack, v, k, _, st in random.sample(by[w], min(2 if w == 'все' else 1, len(by[w]))):
            i += 1
            base = '%02d %s — %s' % (i, w, O.safe(st.replace('+', ''), 34))
            O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
            shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
            shutil.copy(os.path.join(OLD, v, k + '.ogg'), os.path.join(out, base + ' — было.ogg'))
            lst.append('%02d  %-12s %s' % (i, w, st))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        '«+» стоит перед ударной гласной. Послушай «стало».\n\n' + '\n'.join(lst) + '\n')
    miss = sum(1 for r in recs() if not os.path.exists(O.ogg_path(r[1], r[2])))
    O.say('прослушка: %d; без звука: %d' % (i, miss))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1] if len(sys.argv) > 1 else ''
    {'--выбрать': choose, '--убрать': take_out, '--прослушка': listen}[a]()
