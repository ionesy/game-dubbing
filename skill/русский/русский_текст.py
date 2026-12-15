# -*- coding: utf-8 -*-
"""Русский текст для озвучки — переносимый набор правил (собран из Crimson Desert, 15.12.2026).

Цепочка (как в генераторе CD):
  clean_ru → yo_fix (ё-правки.tsv) → fem (род.py, для женских голосов) → RUAccent →
  fix_vse = все/всё (_fix_vse + все_всё.py) → омографы.py → _STRESS_FIX (по фразе) → _WORD_STRESS (по слову) → yo_plus
Использование в новой игре:
  import русский_текст as R
  acc = R.load_ruaccent()
  stressed = R.prepare(acc, 'Ты пришёл?', female=False, en='Did you come?')
Источник правил — дубляж\генератор.py CD (строки clean_ru … _fix_vse). Новое правило в игре — дописать и сюда.
Проверка: python русский_текст.py "фраза" ["фраза" ...]
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


# --- заплатка: pycrfsuite (внутри RUAccent) не открывает пути с кириллицей ---
def _patch_pycrfsuite():
    import tempfile
    import pycrfsuite
    tmp = os.path.join(tempfile.gettempdir(), 'cd-voice-tmp')

    class _Tagger(pycrfsuite.Tagger):
        def open(self, path, *a, **k):
            if not str(path).isascii():
                import shutil
                os.makedirs(tmp, exist_ok=True)
                dst = os.path.join(tmp, os.path.basename(path))
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(path):
                    shutil.copyfile(path, dst)
                path = dst
            return super().open(path, *a, **k)
    pycrfsuite.Tagger = _Tagger

def clean_ru(t):
    # ссылка вплотную к слову: «Проклятые{…#Золотые Листья}» склеивалось в «ПроклятыеЗолотые» (Anatoly, 109, 03.12.2026)
    t = re.sub(r'(?<=[А-Яа-яЁёA-Za-z])(\{[^{}]*#[^{}]*\})', r' \1', t)
    t = re.sub(r'(\{[^{}]*#[^{}]*\})(?=[А-Яа-яЁёA-Za-z])', r'\1 ', t)
    t = re.sub(r'\{[^{}]*#([^{}]*)\}', r'\1', t)    # {Staticinfo:...#Пайлуна} → Пайлуна
    t = re.sub(r'\{[^{}]*\}', ' ', t)
    t = re.sub(r'<[^>]+>', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    # F5 продолжает речь образца: с «...» или тире в начале первые слоги выходили
    # английскими (Клифф, «...Да. Всё так», 19.11.2026) — начало чистим
    t = re.sub(r'^[\s.…—–\-,]+', '', t)
    # «Да-а-а-а!!», «Ура-а-а» — F5 тянет такое неестественно (56, Anatoly 27.11.2026 выбрал «Да!»):
    # слово с растянутой последней буквой → само слово. Смех и крики («Ха-ха-ха», «А-а-а») не трогаем.
    return _STRETCH.sub(lambda m: m.group(1), t)


_STRETCH = re.compile(r'\b([А-Яа-яЁё]+([А-Яа-яЁё]))(?:-\2)+(?![А-Яа-яЁё-])', re.I)   # слово от 2 букв


_FILLERS = {'уже', 'здесь', 'тут', 'там', 'снова', 'сейчас', 'только', 'же', 'ещё', 'еще', 'вместе',
            'об', 'этом', 'давно', 'точно', 'тоже', 'и', 'это', 'так', 'вдруг', 'опять', 'сразу'}
_PLURAL_END = ('ли', 'лись', 'ют', 'ут', 'ят', 'ат', 'ются', 'утся', 'ятся', 'атся', 'ем', 'им', 'ете',
               'ите', 'ые', 'ие', 'ых', 'их', 'ими', 'ыми', 'ы', 'и')
# слова на те же окончания, которые мн. ч. не означают
_NOT_PLURAL = {'ли', 'при', 'ради', 'среди', 'вблизи', 'впереди', 'позади', 'внутри', 'им', 'их', 'ими',
               'ним', 'них', 'ними', 'сим', 'мы', 'вы', 'ты', 'бы', 'вокруг'}
# существительные во мн. ч. на «-а»: «Все чудеса света» (Anatoly, 03.12.2026)
_PLURAL_NOUNS = {'чудеса'}


# Ручные правки ударений поверх RUAccent: (шаблон, функция замены).
# «валить» и приставочные — как сказал Anatoly 20.11.2026: «в+алит, в+алим, св+алит, зав+алит,
# отв+алят» (на «а»), но «вал+ите» (на «и»). Шаблон закрепляет это, что бы ни выдал RUAccent.
# «вывалит» не трогаем — там ударение на «вы».
_GEN_BEFORE = {'этой', 'той', 'одной', 'от', 'из', 'до', 'без', 'для', 'у', 'с', 'со', 'после', 'против', 'вдоль'}


def _volny(m):
    prev = (m.group(1) or '').replace('+', '').strip().lower()
    return m.group(1) + m.group(2) + ('олн+ы' if prev in _GEN_BEFORE else '+олны')


_STRESS_FIX = [
    # «со всем» — всегда «всем» (со всем справлюсь, со всем этим), «всём» после «со» не бывает (Anatoly 12.12.2026)
    (re.compile(r'(?<![\w+])([Сс])\+?о\s+вс\+?[её]\+?м(?![\w+])'), lambda m: m.group(1) + 'о вс+ем'),
    # «в+олны» (мн. ч.: оседлаем волны), «волн+ы» — только родительный после «от/этой/из…» (Anatoly 12.12.2026)
    (re.compile(r'((?:(?<![\w+])[\w+]+\s+)?)([Вв])\+?о\+?л\+?н\+?ы(?![\w+])'), _volny),
    # «Все на берег!», «все по домам», «Все в бой!» — люди, «все» (Anatoly, прослушка «Зажёванный текст», 14.12.2026)
    (re.compile(r'(?<![\w+])([Вв])с\+?ё(?=\s+(?:на\s+б\+?е\+?р\+?[её]\+?г|на\s+б\+?о\+?рт|по\s+д\+?о\+?м\+?ам|в\s+б\+?о\+?й'
                r'|в\s+\+?ат\+?ак\+?у|к\s+\+?ор\+?у\+?ж\+?и\+?ю|по\s+м\+?ест\+?ам|за\s+мн\+?ой)(?![\w+]))'),
     lambda m: m.group(1) + 'с+е'),
    # «все уже на пределе» — люди, «все», не «всё» (Anatoly 12.12.2026)
    (re.compile(r'(?<![\w+])([Вв])с\+?ё(\s+\+?у\+?ж\+?е\s+на\s+пред)'), lambda m: m.group(1) + 'с+е' + m.group(2)),
    # «к том+у времени» (не «к т+ому» — том книги), 12.12.2026
    (re.compile(r'(?<![\w+])([Кк])\s+т\+?о\+?м\+?у(?![\w+])'), lambda m: m.group(1) + ' том+у'),
    (re.compile(r'(?<![\w+])((?:[Зз]а|[Пп]о|[Нн]а|[Оо]т|[Сс]|[Оо]б|[Рр]аз|[Уу]|[Пп]ри|[Пп]ере|[Пп]од|[Дд]о)?)\+?'
                r'([Вв])\+?а\+?л\+?(ит|ят|им|ишь|ите)(?![\w+])'),
     lambda m: m.group(1) + m.group(2) + ('ал+ите' if m.group(3) == 'ите' else '+ал' + m.group(3))),
    # «ни черт+а», «ни хрен+а», «ни хер+а» (= ничего, нисколько) — ударение на последний слог, без ё (Anatoly 10.12.2026)
    (re.compile(r'(?<![\w+])([Нн])\+?и\s+ч\+?[её]\+?рт\+?а(?![\w+])'), lambda m: m.group(1) + 'и черт+а'),
    (re.compile(r'(?<![\w+])([Нн])\+?и\s+хр\+?е\+?н\+?а(?![\w+])'), lambda m: m.group(1) + 'и хрен+а'),
    (re.compile(r'(?<![\w+])([Нн])\+?и\s+х\+?е\+?р\+?а(?![\w+])'), lambda m: m.group(1) + 'и хер+а'),
]


def fix_stress(stressed):
    for pat, rep in _STRESS_FIX:
        stressed = pat.sub(rep, stressed)
    return fix_words(stressed)


# Словарь ударений Anatoly (прослушка 03.12.2026): слово целиком (без «+», строчными) → номер ударной буквы.
_WORD_STRESS = [
    (re.compile(r'солумен\w*'), 5),      # Солум+ен
    (re.compile(r'пайлун\w*'), 4),       # Пайл+ун, Пайл+уна
    (re.compile(r'азериан\w*'), 2),      # Аз+ериан
    (re.compile(r'пайвел\w*'), 4),       # Пайв+ел, Пайв+еле
    (re.compile(r'веллуа'), 1),          # В+еллуа
    (re.compile(r'гортхак\w*'), 1),      # Г+ортхак, Г+ортхака
    (re.compile(r'мариус\w*'), 1),       # М+ариус
    (re.compile(r'шакату'), 5),          # Шакат+у
    # прокл+ятые, прокл+ятый, прокл+ятая, прокл+ятие; но краткие и «проклятое» — на «о»: пр+оклят, пр+оклята,
    # пр+оклято, пр+окляты, пр+оклятое (Anatoly, прослушка «после правки» 57, 58, 61–63, 03.12.2026)
    (re.compile(r'проклят(|а|о|ы|ое)'), 2),
    (re.compile(r'проклят\w+'), 5),
    (re.compile(r'кругом'), 4),          # круг+ом (= вокруг)
    (re.compile(r'ушк(и|ах|ам|ами)'), 0),  # +ушках
    (re.compile(r'ноги'), 1),            # н+оги
    (re.compile(r'трус(ы|ов|ам|ами)'), 2),  # тр+усы
    (re.compile(r'тяжеленн\w*'), 5),   # тяжел+енная, без ё (Anatoly 10.12.2026)
    (re.compile(r'хреновин\w*'), 4),   # хрен+овина (Anatoly 10.12.2026)
    (re.compile(r'стро(ишь|ит|им|ите|ят)(ся)?'), 3),   # стр+оишь (Anatoly, большая проверка 10/07, 12.12.2026)
    # омографы, где RUAccent ошибался (разбор ударения-омографы.tsv, 12.12.2026): «всё +уже?» ×16, «я п+оняла» ×13,
    # «перед+охнуть» (= отдохнуть), «д+олжно быть»; «замка» в игре — почти всегда за́мок (крепость), не замо́к
    (re.compile(r'уже'), 2),             # уж+е
    (re.compile(r'поняла'), 5),          # понял+а
    (re.compile(r'передохнуть'), 8),     # передохн+уть
    (re.compile(r'должно'), 5),          # должн+о
    (re.compile(r'замка'), 1),           # з+амка
    (re.compile(r'ворот(а|ам|ами|ах)'), 3),   # вор+ота, вор+отах — второй слог во всех формах (Anatoly 12.12.2026)
]


_TEMP = re.compile(r'темп(|а|е|у|ом|ы|ов|ам|ами|ах)')   # не «температура»


def _word_fix(m):
    w = m.group(0)
    plain = w.replace('+', '')
    low = plain.lower()
    if low in ('берег', 'берёг'):        # всегда б+ерег (сушa): «Берег уже близко!», не «берёг» (Anatoly 14.12.2026)
        return plain[0] + '+' + plain[1:].replace('ё', 'е')
    if low in ('съем', 'съём'):          # «съем» как еду, не «съём» (096)
        return plain[:2] + '+' + ('Е' if plain[2].isupper() else 'е') + plain[3:]
    for pat, i in _WORD_STRESS:
        if pat.fullmatch(low):
            w = plain[:i] + '+' + plain[i:]
            break
    if _TEMP.fullmatch(low):             # «темп» пишется через «е», звучит «тэмп» (Anatoly, 03.12.2026)
        w = re.sub('е', 'э', w, count=1)
    if low.startswith('деменисс'):       # двойное «сс» F5 тянет — читать как одно (Anatoly 03.12.2026)
        w = re.sub('сс', 'с', w, count=1)
    return w


_GOLOVY = re.compile(r'(?i)(?<![\w+])г\+?о\+?л\+?о\+?в\+?ы(?=\s+не\s+сн)')   # «головы не сносить» — голов+ы (136)


def fix_words(stressed):
    stressed = _GOLOVY.sub(lambda m: ('Г' if m.group(0)[0].isupper() else 'г') + 'олов+ы', stressed)
    return re.sub(r'[\w+]+', _word_fix, stressed)


def fix_vse(src, stressed, en=''):
    """Правки ударений поверх RUAccent: «все/всё» (ниже + все_всё.py по контексту и английскому тексту en),
    омографы (омографы.py: «останов+ите!», «л+ичные», «дв+ери»…), _STRESS_FIX и словарь _WORD_STRESS."""
    import все_всё
    import омографы
    return yo_plus(fix_stress(омографы.apply(все_всё.apply(src, _fix_vse(src, stressed), en))))


def yo_plus(stressed):
    """«+» перед «ё» в словах без знака ударения: RUAccent его не ставит, а F5 тогда читает «ё»-слово как придётся
    («Личные счёты» — Anatoly, проба «Ё — проба»: со знаком правильнее, 03.12.2026)."""
    return re.sub(r'[\w+]+', lambda m: m.group(0) if '+' in m.group(0) else re.sub('([ёЁ])', r'+\1', m.group(0),
                                                                                       count=1), stressed)


def _fix_vse(src, stressed):
    """RUAccent часто читает «все» как «всё» («мы все смогли» → «всё», 19.11.2026:
    примерно 4 из 10 таких замен неверны). Если в исходнике «все» без ё,
    возвращаем «все», когда рядом явный признак множественного числа:
    мы/вы/они перед словом, «где все», глагол или прилагательное во мн. ч. после."""
    sw = re.findall(r"[\w+]+|[^\w+]+", stressed)
    words = [i for i, t in enumerate(sw) if re.match(r'[\w+]', t)]
    plain = [sw[i].replace('+', '').lower() for i in words]
    src_words = re.findall(r'\w+', src.lower())
    if plain != [w.replace('+', '') for w in src_words] and len(plain) != len(src_words):
        return stressed
    for n, i in enumerate(words):
        if plain[n] != 'всё' or src_words[n] != 'все':
            continue
        prev = plain[n - 1] if n else ''
        sep = sw[i + 1] if i + 1 < len(sw) else ''
        if sep.startswith('-'):            # всё-таки, всё-равно — верно
            continue
        if n + 1 < len(plain) and plain[n + 1] in ('еще', 'ещё', 'же', 'равно', 'таки'):
            continue                       # всё ещё, всё же, всё равно
        after = ''
        for m in range(n + 1, len(plain)):
            if re.search(r'[.,!?;:—–…]', ''.join(sw[words[m - 1] + 1:words[m]])):
                break                      # за знаком препинания — уже другая часть фразы
            if plain[m] not in _FILLERS:
                after = plain[m]
                break
        if after.endswith(('ти', 'чь')):   # инфинитив: «все занести»
            after = ''
        nxt = plain[n + 1] if n + 1 < len(plain) else ''
        plural = ((prev in ('мы', 'вы', 'они') and nxt not in ('это', 'то', 'что'))   # «мы всё это делали»
                  or (prev == 'где' and not after)
                  or (after and after not in _NOT_PLURAL and after.endswith(_PLURAL_END))
                  or after in _PLURAL_NOUNS)
        if plural:
            sw[i] = ('В' if sw[i][0] in 'ВB' else 'в') + 'с+е'
    return ''.join(sw)



def fix_onnx_inputs(acc):
    """RUAccent: токенизатор иногда не отдаёт token_type_ids, а модель их требует
    (245 реплик упали так 18.11.2026) — дописываем нули сами."""
    for obj in vars(acc).values():
        s = getattr(obj, 'session', None)
        if s is None or not hasattr(s, 'get_inputs'):
            continue
        need = [i.name for i in s.get_inputs()]

        def run(out, feed, *a, _run=s.run, _need=need, **k):
            if 'token_type_ids' in _need and 'token_type_ids' not in feed and 'input_ids' in feed:
                feed = dict(feed, token_type_ids=np.zeros_like(feed['input_ids']))
            return _run(out, feed, *a, **k)
        s.run = run



YO_FILE = os.path.join(HERE, 'ё-правки.tsv')
_YO = None


def yo_fix(t):
    """«ё» там, где перевод пишет «е», а RUAccent её не находит («ползет» читалось через «е», Anatoly 10.12.2026).
    Список — ё-правки.tsv (из скан_ё.py, проверен вручную): слово<TAB>правильно."""
    global _YO
    if _YO is None:
        _YO = {}
        if os.path.exists(YO_FILE):
            for line in open(YO_FILE, encoding='utf-8').read().splitlines():
                p = line.split('\t')
                if len(p) >= 2 and not line.startswith('#'):
                    _YO[p[0].strip().lower()] = p[1].strip().lower()
    if not _YO:
        return t

    def one(m):
        w = m.group(0)
        y = _YO.get(w.lower())
        if not y:
            return w
        return y[0].upper() + y[1:] if w[0].isupper() else y
    return re.sub(r'[А-Яа-яЁё]+', one, t)



def load_ruaccent():
    """RUAccent с настройками CD: turbo3.1, словарь, не tiny."""
    _patch_pycrfsuite()
    from ruaccent import RUAccent
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    fix_onnx_inputs(acc)
    return acc


def prepare(acc, text, female=False, en=''):
    """Текст субтитра → строка с ударениями «+» для F5."""
    t = yo_fix(clean_ru(text))
    if female:
        from род import fem
        t = fem(t)
    return fix_vse(t, acc.process_all(t), en)


if __name__ == '__main__':
    import sys
    sys.path.insert(0, HERE)
    a = load_ruaccent()
    for s in sys.argv[1:]:
        print(prepare(a, s))
