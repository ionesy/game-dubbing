"""Шаг 1 (03.12.2026): папки на прослушку Anatoly — у каждой реплики «наш» и «оригинал».
  Ударения\ — частые имена/названия игры и слова с двумя ударениями: по одной короткой фразе на слово,
             в список.txt — как ударение размечено сейчас.
  Женские голоса\ — по фразе на голос из женские-голоса.txt (правильно ли записаны в женщины).
  Короткие высокие\ — короткие реплики, переозвученные после тишины и вышедшие выше обычного голоса.
Только читает дубляж, ничего не меняет."""
import os
import re
import shutil
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

OUT = os.path.join(O.OUT_ROOT, 'Прослушка 03.12')
OMO = ('замок замка замке замки мука муки орган органы атлас кругом дорогой дорогие пропасть пропасти полки '
       'стрелки белки воды руки ноги головы стены горы земли части слова дома леса города пары сорока '
       'плачу парить засыпать хлопок уже ведь трусы ирис кирка кирки пили жилы ели лились сосны').split()
N_NAMES = 120


def clean(t):
    t = re.sub(r'\{[^{}]*#([^{}]*)\}', r'\1', t)
    return re.sub(r'\{[^{}]*\}|<[^>]+>', ' ', t)


def tokens(t):
    return re.findall(r'[А-Яа-яЁё][А-Яа-яЁё\-]*', t)


def names_counter(rows):
    """Слова с заглавной не в начале предложения — имена и названия."""
    c = Counter()
    for _, r in rows:
        t = clean(r['текст'])
        for sent in re.split(r'[.!?…]+\s*', t):
            ws = tokens(sent)
            for w in ws[1:]:
                if w[0].isupper() and len(w) > 2:
                    c[w] += 1
    return c


def pick_line(rows_by_word, w, have):
    cand = [(len(clean(r['текст'])), pack, r) for pack, r in rows_by_word.get(w, [])
            if 15 <= len(clean(r['текст'])) <= 90 and (r['голос'], r['ключ']) in have]
    return min(cand, key=lambda x: x[0])[1:] if cand else None


def put(folder, name, pack, r):
    v, k = r['голос'], r['ключ']
    shutil.copy2(O.ogg_path(v, k), os.path.join(folder, name + ' — наш.ogg'))
    wem = O.wem_path(pack, v, k)
    if os.path.exists(wem):
        O.decode(wem, os.path.join(folder, name + ' — оригинал.wav'))


def main():
    rows = O.rows_all()
    have = {(r['голос'], r['ключ']) for _, r in rows if os.path.exists(O.ogg_path(r['голос'], r['ключ']))}
    by_word = defaultdict(list)
    for pack, r in rows:
        for w in set(tokens(clean(r['текст']))):
            by_word[w].append((pack, r))
            if w.lower() != w:
                by_word[w.lower()].append((pack, r))
    words = [w for w, n in names_counter(rows).most_common() if n >= 3][:N_NAMES]
    words += [w for w in OMO if w in by_word]
    from ruaccent import RUAccent
    import генератор as G
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    d = os.path.join(OUT, 'Ударения')
    os.makedirs(d, exist_ok=True)
    lst, n = [], 0
    for i, w in enumerate(words, 1):
        if i % 10 == 0:
            O.progress(i, len(words), 'ударения')
        got = pick_line(by_word, w, have)
        if not got:
            continue
        pack, r = got
        text = G.clean_ru(G.src_text(r))
        st = G.fix_vse(text, acc.process_all(text))
        mark = next((x.strip('.,!?…«»"—:;()') for x in st.split() if x.replace('+', '').strip('.,!?…«»"—:;()').lower() == w.lower()), '?')
        n += 1
        name = '%03d %s' % (n, w)
        put(d, name, pack, r)
        lst.append('%03d  %-16s сейчас: %-18s | %s' % (n, w, mark, st))
    open(os.path.join(d, 'список.txt'), 'w', encoding='utf-8-sig').write(
        'Ударения: послушай «наш» и напиши номера, где ударение в слове неверное (и как правильно).\n'
        '«+» стоит ПЕРЕД ударной гласной. Иногда модель не слушается разметки — тогда пометка верная, а звучит неверно.\n\n'
        + '\n'.join(lst))
    # женские голоса
    d = os.path.join(OUT, 'Женские голоса')
    os.makedirs(d, exist_ok=True)
    fem = sorted(G.female_voices())
    lst = []
    for i, v in enumerate(fem, 1):
        cand = [(len(clean(r['текст'])), p, r) for p, r in rows if r['голос'] == v and 30 <= len(clean(r['текст'])) <= 120
                and (v, r['ключ']) in have]
        if not cand:
            continue
        _, pack, r = sorted(cand, key=lambda x: x[0])[len(cand) // 2]
        name = '%02d %s — %s' % (i, v, O.safe(r['текст'], 35))
        put(d, name, pack, r)
        lst.append('%02d %s: %s' % (i, v, clean(r['текст'])))
    open(os.path.join(d, 'список.txt'), 'w', encoding='utf-8-sig').write(
        'Эти голоса записаны как ЖЕНСКИЕ (их текст переводится в женский род). Если на оригинале мужчина — скажи номер.\n\n'
        + '\n'.join(lst))
    # короткие высокие
    d = os.path.join(OUT, 'Короткие высокие')
    os.makedirs(d, exist_ok=True)
    pick = {}
    for line in open(os.path.join(O.DONE, 'подбор.tsv'), encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) == 3:
            pick[(p[0], p[1])] = p[2]
    idx = {(r['голос'], r['ключ']): (pack, r) for pack, r in rows}
    man = O.manual_set()
    n, lst = 0, []
    for (v, k), why in pick.items():
        m = re.search(r'→([^;]*)', why)
        if 'тишина' in why and m and 'высоко' in m.group(1) and (v, k) in idx and (v, k) not in man \
                and os.path.exists(O.ogg_path(v, k)):
            n += 1
            pack, r = idx[(v, k)]
            put(d, '%02d %s — %s' % (n, v, O.safe(r['текст'], 30)), pack, r)
            lst.append('%02d %s: %s' % (n, v, clean(r['текст'])))
    open(os.path.join(d, 'список.txt'), 'w', encoding='utf-8-sig').write(
        'Короткие реплики, переозвученные после «тишины»: вышли выше обычного голоса. Номера, где пищит — переделаю.\n\n'
        + '\n'.join(lst))
    O.say('готово: ударения %d слов, женские %d, короткие %d' % (len(os.listdir(os.path.join(OUT, 'Ударения'))) // 2,
                                                              len(fem), n))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
