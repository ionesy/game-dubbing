r"""«все» или «всё» (03.12.2026, Anatoly: «Все на взводе» звучало «всё»). Заменяет одноразовый
скрипт 19.11 с тем же именем (его правило «мы все / все + глагол мн. ч.» вошло сюда).
В тексте игры «все» без точек стоит и там, где «всё»; RUAccent угадывает и часто ошибается
(в половине из ~1200 случаев выбирал «всё», заметная часть — неверно).
Решаем по русскому контексту (pymorphy3: часть речи и число следующего слова), где он молчит —
по английскому тексту реплики (everyone → все, everything → всё). None — оставить как решил RUAccent.
Вызывается из генератор.fix_vse()."""
import re

_M = []


def morph():
    if not _M:
        import pymorphy3
        _M.append(pymorphy3.MorphAnalyzer())
    return _M[0]


YO_NEXT = {'равно', 'еще', 'ещё', 'же', 'таки', 'это', 'то', 'было', 'будет', 'есть', 'из-за', 'для', 'остальное',
           'подряд', 'заново', 'сначала', 'прочее'}
PL_NEXT = {'эти', 'те', 'наши', 'ваши', 'свои', 'мои', 'твои', 'мы', 'вы', 'они', 'вместе', 'разом', 'остальные',
           'люди', 'трое', 'четверо', 'двое', 'сюда', 'назад', 'вперёд', 'вперед', 'наружу', 'прочь'}
# «Все сюда!», «Все назад!» — все (люди)
FILL = {'просто', 'сразу', 'уже', 'здесь', 'тут', 'там', 'снова', 'вдруг', 'только', 'так', 'теперь', 'сейчас',
        'постоянно', 'всегда', 'немного', 'слишком', 'точно', 'тоже', 'бы', 'вот', 'опять', 'давно', 'нынче',
        'наконец', 'обязательно', 'действительно', 'вообще', 'очень', 'абсолютно', 'никогда', 'не', 'и'}
EN_PL = re.compile(r"(?i)\b(everyone|everybody|every one of|all of (you|us|them|those|these)|we all|you all|"
                   r"they all|y'all|the others|all who|all are|all were|all have)\b")
EN_SG = re.compile(r"(?i)\b(everything|it's all|that's all|all is|all's|all of it|all set|all right|all good|"
                   r"all fine|all well)\b")


def by_word(w):
    """Решение по слову после «все» (уже без наречий-заполнителей)."""
    m = morph()
    if not m.word_is_known(w):
        return None                                      # имена и выдуманные слова («Эрнанд») не угадываем
    ps = m.parse(w)
    top = ps[0].tag
    if top.POS in ('PREP', 'CONJ', 'PRCL', 'INTJ'):
        return None
    if top.POS in ('ADVB', 'PRED', 'COMP'):
        return 'всё'                                     # всё хорошо, всё ясно, всё больше
    if top.POS == 'VERB':
        if 'plur' in top:
            return 'все'                                 # все узнают, все ушли
        if 'sing' in top and ('3per' in top or 'neut' in top):
            return 'всё'                                 # всё закончится, всё было
        return None
    if top.POS in ('ADJS', 'PRTS'):
        if 'plur' in top:
            return 'все'                                 # все едины, все готовы
        if 'neut' in top:
            return 'всё'                                 # всё готово
        return None
    # существительное / прилагательное во мн. ч. в им. или вин. падеже — «все силы», «все новости»
    for p in ps[:3]:
        t = p.tag
        if t.POS in ('NOUN', 'ADJF', 'PRTF', 'NPRO') and 'plur' in t and ('nomn' in t or 'accs' in t):
            return 'все'
    return None


PUNCT = re.compile(r'[.,!?;:—–…»«"*()]')


def is_adv(w):
    m = morph()
    return m.word_is_known(w) and m.parse(w)[0].tag.POS == 'ADVB'


def scan_after(words, seps, i):
    """Первое значимое слово после «все» в той же части фразы (наречия и заполнители пропускаем).
    → (слово или '', пропустили ли наречие)."""
    j, adv = i + 1, False
    while j < len(words) and not PUNCT.search(seps[j - 1]):
        w = words[j]
        if w in FILL:
            j += 1
            continue
        if is_adv(w) and j + 1 < len(words) and not PUNCT.search(seps[j]):
            adv = True
            j += 1
            continue
        return w, adv
    return '', adv


def decide(words, i, seps, en):
    """words — слова реплики (строчные, без «+»), i — индекс «все», seps[k] — что стоит после слова k,
    en — английский текст. 'все', 'всё' или None."""
    sep_after = seps[i]
    nxt = words[i + 1] if i + 1 < len(words) else ''
    nxt2 = words[i + 2] if i + 2 < len(words) else ''
    prev = words[i - 1] if i else ''
    s = sep_after.strip()
    if s.startswith('-'):
        return None                                      # всё-таки
    punct = bool(PUNCT.search(sep_after))
    if s == ',' and nxt == 'что':
        return 'всё'                                     # всё, что…
    if s == ',' and nxt == 'кто':
        return 'все'                                     # все, кто…
    if not punct and nxt:
        if nxt in YO_NEXT or (nxt == 'из' and nxt2 == 'за') or (nxt == 'в' and nxt2 == 'порядке') \
                or (nxt == 'те' and nxt2 == 'же'):
            return 'всё'                                 # всё равно, всё из-за…, всё в порядке, всё те же
        if nxt in PL_NEXT or (nxt == 'до' and nxt2 in ('одного', 'одной', 'единого', 'единой')):
            return 'все'                                 # все эти, все до одного
    if prev in ('мы', 'вы', 'они') and nxt not in ('это', 'то', 'что'):
        return 'все'                                     # вы все здесь, они все заодно
    if prev in ('слушайте', 'послушайте', 'смотрите', 'глядите', 'внимайте') and (punct or not nxt):
        return 'все'                                     # «Слушайте все!»
    if prev.endswith(('ите', 'йте', 'итесь', 'йтесь')) and len(prev) > 4 and nxt not in ('это', 'то', 'что'):
        if any(p.tag.POS == 'VERB' and 'impr' in p.tag and 'intr' in p.tag for p in morph().parse(prev)):
            return 'все'                                 # «Подходите все!» (но «Забирайте всё!» — переходный)
    if not punct and nxt:
        w, adv = scan_after(words, seps, i)
        d = by_word(w) if w else None
        if prev == 'это':
            t = morph().parse(w)[0].tag if w else None
            return 'все' if (t is not None and t.POS in ('VERB', 'ADJS', 'PRTS') and 'plur' in t) else 'всё'
            # это всё сплетни, но «это все знают», «за это все должны»
        if d:
            return d
    if (punct or not nxt) and (prev == 'это' or (prev == 'вот') or (prev == 'и' and i >= 2 and words[i - 2] == 'вот')):
        return 'всё'                                     # это всё, вот и всё
    pl, sg = bool(EN_PL.search(en or '')), bool(EN_SG.search(en or ''))
    if pl and not sg:
        return 'все'
    if sg and not pl:
        return 'всё'
    return None


def apply(src, stressed, en=''):
    """Расставить «вс+е» / «вс+ё» в размеченном тексте там, где в исходнике «все» без точек."""
    sw = re.findall(r"[\w+]+|[^\w+]+", stressed)
    idx = [k for k, t in enumerate(sw) if re.match(r'[\w+]', t)]
    plain = [sw[k].replace('+', '').lower() for k in idx]
    src_words = re.findall(r'\w+', src.lower())
    if [w.replace('ё', 'е') for w in plain] != [w.replace('ё', 'е') for w in src_words]:
        return stressed                                  # не сопоставилось — не трогаем
    seps = [sw[k + 1] if k + 1 < len(sw) and not re.match(r'[\w+]', sw[k + 1]) else '' for k in idx]
    for n, k in enumerate(idx):
        if src_words[n] != 'все':
            continue
        d = decide(src_words, n, seps, en)
        if d:
            sw[k] = ('В' if sw[k][0] in 'ВB' else 'в') + ('с+ё' if d == 'всё' else 'с+е')
    return ''.join(sw)
