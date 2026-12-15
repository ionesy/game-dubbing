# -*- coding: utf-8 -*-
"""Скан для женской версии: NPC обращаются к герою в мужском роде (14.12.2026, коммент AkiraAkane на Nexus:
«Серогривый», «пришёл Серогривый», «необразованный дикарь»). Только для дополнения «Female Kliff and Oongka»,
основной мод не трогается.
  python к_героине.py  →  дубляж-женский\к-героине\кандидаты.tsv, итог.txt
Что меняем:
  • «Серогривый» в ед. числе (обращение и о герое) → «Серогривая», падежи; мн. число («Серогривые») — отряд, не трогаем;
  • после «ты» в той же части фразы: прош. время -л → -ла, краткие (прав, готов, должен) и полные (такой умный)
    прилагательные, «сам/один», мужские слова о человеке (дикарь → дикарка);
  • о герое в 3-м лице: «Серогривый пришёл» → «Серогривая пришла».
Кому сказано: в сцене (тот же префикс ключа или соседние номера questdialog) есть реплики Клиффа/Оонгки —
«к герою»; фоновые фразы aidialog* — «к герою (фон)»; сцены, где говорит Дамиан-игрок, — пропуск; иначе «проверить».
"""
import collections
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402
import род                      # noqa: E402

HEROES = {'unique_kliff', 'unique_oongka'}
OUT = os.path.join(B.ROOT, 'дубляж-женский', 'к-героине')
WORD = re.compile(r'[А-Яа-яЁё]+')

# «Серогрив-» в ед. числе; мн. число («Серогривые», «Серогривых», «Серогривыми») — отряд, не трогаем
GREY_FIXED = {'серогривый': 'серогривая', 'серогривому': 'серогривой', 'серогривом': 'серогривой'}
PREP_GEN = {'у', 'от', 'до', 'из', 'для', 'без', 'около', 'возле', 'против', 'ради', 'кроме', 'после', 'среди',
            'вместо', 'мимо', 'вокруг', 'со', 'с', 'нет', 'насчёт', 'насчет', 'со стороны'}
PREP_INS = {'с', 'со', 'перед', 'над', 'под', 'за', 'между'}
GENERIC = {'одного', 'каждого', 'любого', 'другого', 'какого-то', 'какого-нибудь', 'ни', 'никакого', 'ещё', 'еще'}
VERB_END = ('ть', 'ться', 'л', 'ла', 'ли', 'ло', 'ю', 'ешь', 'ет', 'ем', 'ете', 'ут', 'ют', 'ит', 'ят', 'ат', 'ишь',
            'ите', 'лся', 'лась', 'ся', 'ай', 'яй', 'уй', 'ей', 'ой', 'ите')
NOUN_END = ('ия', 'ие', 'ния', 'ние', 'ость', 'ости', 'ья', 'ье', 'ню', 'дух', 'духа', 'деяния', 'имя', 'имени',
            'слава', 'славу', 'славы', 'сила', 'силу', 'силы', 'долг', 'отряд', 'отряда', 'меч', 'меча', 'помощь',
            'мощь', 'честь', 'кровь', 'смерть', 'жизнь', 'голову', 'голова', 'головы', 'дом', 'лагерь', 'лагеря',
            'приход', 'победа', 'победу', 'рассказ', 'историю', 'лицо', 'взгляд', 'поступок', 'подвиг', 'подвиги', 'путь')
EN_POSS = [False]
COPULA2 = {'выглядишь', 'кажешься', 'становишься', 'станешь', 'являешься', 'считаешься', 'остаёшься', 'остаешься'}
LORD = {'господин': 'госпожа', 'господину': 'госпоже', 'господином': 'госпожой', 'господине': 'госпоже'}

# мужские слова о человеке → женские; только именительный (обращение, «ты — дикарь»)
NOUN = {
    'дикарь': 'дикарка', 'чужак': 'чужачка', 'наёмник': 'наёмница', 'наемник': 'наёмница', 'дурак': 'дура',
    'глупец': 'глупышка', 'парень': 'девушка',
    'приятель': 'подруга', 'дружище': 'подруга', 'дружок': 'подружка', 'братец': 'сестрица',
    'братишка': 'сестрёнка', 'юноша': 'девушка', 'юнец': 'девчонка', 'малец': 'девчонка',
    'странник': 'странница', 'путник': 'путница', 'незнакомец': 'незнакомка', 'чужестранец': 'чужестранка',
    'мерзавец': 'мерзавка', 'негодяй': 'негодяйка', 'предатель': 'предательница', 'воришка': 'воровка',
    'трус': 'трусиха', 'лжец': 'лгунья', 'обманщик': 'обманщица', 'счастливчик': 'счастливица',
    'новичок': 'новенькая', 'сопляк': 'соплячка', 'бездельник': 'бездельница', 'хвастун': 'хвастунья',
    'болтун': 'болтушка', 'наглец': 'нахалка', 'нахал': 'нахалка', 'простак': 'простушка',
    'победитель': 'победительница', 'спаситель': 'спасительница', 'избранник': 'избранница',
    'красавчик': 'красавица', 'бедняга': 'бедняжка', 'грубиян': 'грубиянка', 'жулик': 'жульница',
    'мошенник': 'мошенница', 'друг': 'подруга', 'смертный': 'смертная', 'рассказчик': 'рассказчица',
    'охотник': 'охотница', 'маньяк': 'маньячка', 'бездарь': 'бездарь', 'неудачник': 'неудачница', 'лентяй': 'лентяйка',
    'слабак': 'слабачка', 'дурачок': 'дурочка', 'шутник': 'шутница', 'мастер': 'мастерица', 'помощник': 'помощница',
    'спутник': 'спутница', 'товарищ': 'подруга', 'чудак': 'чудачка', 'проходимец': 'проходимка', 'безумец': 'безумица',
    'наивный': 'наивная', 'бессердечный': 'бессердечная', 'малый': 'девчонка', 'герой': 'героиня', 'воин': 'воительница',
    'гость': 'гостья', 'вор': 'воровка', 'торговец': 'торговка', 'старина': 'подруга', 'здоровяк': 'силачка',
    'силач': 'силачка', 'мужик': 'баба', 'парнишка': 'девчушка', 'малыш': 'малышка',
    'подлец': 'подлая', 'урод': 'уродина', 'скотина': 'скотина', 'глупыш': 'глупышка', 'хитрец': 'хитрюга',
    'умник': 'умница', 'молодчик': 'молодка', 'искатель': 'искательница', 'шпион': 'шпионка', 'лазутчик': 'лазутчица',
    'посетитель': 'посетительница',
}
NOUN = {k: v for k, v in NOUN.items() if k != v}
NOUN_UNSURE = {'друг', 'герой', 'воин', 'гость', 'вор', 'торговец', 'старина', 'здоровяк', 'силач',
               'мужик', 'подлец', 'молодчик', 'искатель', 'дружище', 'приятель', 'дружок'}
# слово-прилагательное в списке: «смертный» — существительное только без слова после («Ты всего лишь смертный»),
# «подписала себе смертный приговор» — нет (15.12.2026)
NOUN_ADJ = {k for k in NOUN if k.endswith(('ый', 'ий', 'ой'))}


def _ins_m(w):
    if w.endswith(('ь', 'й')):
        return w[:-1] + 'ем'
    if w.endswith(('а', 'я')):
        return None
    return w + ('ем' if w[-1] in 'жшчщц' else 'ом')


def _ins_f(w):
    if w.endswith('ца'):
        return w[:-1] + 'ей'
    if w.endswith('ья'):
        return w[:-1] + 'ей'
    if w.endswith('я'):
        return w[:-1] + 'ей'
    if w.endswith('а'):
        return w[:-1] + ('ей' if w[-2] in 'жшчщ' else 'ой')
    return None


# творительный: «ты не выглядишь обычным посетителем» → «обычной посетительницей» (15.12.2026)
NOUN_INS = {}
for _m, _f in NOUN.items():
    if _m in NOUN_ADJ or _m in NOUN_UNSURE:
        continue
    _a, _b = _ins_m(_m), _ins_f(_f)
    if _a and _b:
        NOUN_INS[_a] = _b
NOUN_INS.update({'гостем': 'гостьей', 'героем': 'героиней', 'другом': 'подругой', 'воином': 'воительницей'})
# «уйдёшь отсюда живым», «вернёшься целым», «тебе не уйти живым» — сказуемое в творительном (15.12.2026)
PRED_INS = {'живым', 'целым', 'невредимым', 'здоровым', 'свободным', 'победителем', 'целёхоньким', 'целехоньким'}
ADJ_OJ = {'такой', 'какой', 'другой', 'молодой', 'простой', 'золотой', 'крутой', 'живой', 'злой', 'слепой',
          'глухой', 'немой', 'тупой', 'большой', 'дорогой', 'родной', 'чужой', 'смешной', 'никакой', 'лихой',
          'худой', 'седой', 'плохой', 'неплохой', 'святой', 'деловой', 'боевой', 'шальной', 'густой', 'пустой',
          'больной', 'хромой', 'прямой', 'крутой', 'заводной', 'смурной', 'чудной', 'дурной', 'озорной'}
NOT_ADJ = {'гений', 'кий', 'змий', 'вий', 'господний', 'дмитрий', 'геннадий', 'юрий', 'серогривый', 'бий'}
SHORT2 = {'хорош': 'хороша', 'плох': 'плоха', 'умён': 'умна', 'умен': 'умна', 'глуп': 'глупа',
          'смешон': 'смешна', 'красив': 'красива', 'молод': 'молода', 'слаб': 'слаба', 'храбр': 'храбра',
          'смел': 'смела', 'хитёр': 'хитра', 'хитер': 'хитра', 'упрям': 'упряма', 'жесток': 'жестока',
          'щедр': 'щедра', 'добр': 'добра', 'честен': 'честна', 'прекрасен': 'прекрасна', 'мил': 'мила',
          'цел': 'цела', 'силён': 'сильна', 'силен': 'сильна', 'безумен': 'безумна', 'опасен': 'опасна',
          'интересен': 'интересна', 'странен': 'странна', 'настойчив': 'настойчива', 'терпелив': 'терпелива',
          'любопытен': 'любопытна', 'наивен': 'наивна', 'смешон': 'смешна', 'нужен': 'нужна', 'ловок': 'ловка',
          'быстр': 'быстра', 'крут': 'крута', 'велик': 'велика', 'горд': 'горда', 'пьян': 'пьяна',
          'болен': 'больна', 'одинок': 'одинока', 'беспомощен': 'беспомощна', 'неправ': 'неправа',
          'знаменит': 'знаменита', 'известен': 'известна', 'полезен': 'полезна', 'серьёзен': 'серьёзна',
          'серьезен': 'серьёзна', 'достоин': 'достойна', 'похож': 'похожа', 'груб': 'груба', 'туп': 'тупа'}
NOT_VERB2 = {'стрел', 'сил', 'тел', 'дел', 'крыл', 'пчел', 'игл', 'мел', 'масел', 'сёл', 'смысл', 'зол', 'замысел',
             'умысел', 'вымысел', 'промысел', 'узел', 'помысел', 'мысл', 'посыл', 'пыл', 'могил'}
STOP = {'я', 'он', 'она', 'оно', 'они', 'мы', 'вы', 'кто', 'который', 'которая', 'которые', 'которого',
        'которому', 'которым', 'чтобы', 'если', 'когда', 'пока', 'потому', 'кого', 'чей', 'чья'}
# общего рода: слово не меняется, прилагательное перед ним — да («дерзкий выскочка» → «дерзкая выскочка»)
COMMON = {'выскочка', 'бродяга', 'пьяница', 'обжора', 'зануда', 'неряха', 'сирота', 'невежда', 'недотёпа',
          'растяпа', 'умница', 'тупица', 'ябеда', 'задира', 'соня', 'тварь', 'скотина', 'дрянь', 'падла', 'гадина',
          'неумеха', 'плакса', 'трусишка', 'малявка', 'деревенщина', 'жадина', 'коротышка', 'бедолага', 'кроха'}
PREP_AFTER = {'в', 'во', 'на', 'из', 'с', 'со', 'среди', 'для', 'по', 'у', 'до', 'от', 'как', 'к', 'перед'}
PARTICLE = {'же', 'ведь', 'ли', 'уж', 'ещё', 'еще', 'и', 'очень', 'так', 'просто', 'весьма', 'вообще',
            'действительно', 'правда', 'совсем', 'слишком', 'вправду', 'всё-таки', 'сегодня', 'тоже', 'уже',
            'точно', 'совершенно', 'вполне', 'настолько', 'такой', 'какой', 'не', 'бы'}
SECOND = {'ты', 'тебя', 'тебе', 'тобой', 'твой', 'твоя', 'твоё', 'твое', 'твои', 'твоего', 'твоей', 'твоих',
          'твоим', 'твоему', 'вы', 'вас', 'вам', 'ваш', 'ваша', 'ваше', 'ваши', 'вашего', 'вашей'}
THIRD = {'он', 'его', 'ему', 'им', 'ним', 'него', 'нему', 'нём', 'нем', 'они', 'их', 'них'}
VOC_LEAD = {'эй', 'ну', 'мой', 'о', 'ах', 'слышь', 'а', 'ох', 'милый', 'дорогой', 'юный', 'молодой', 'старый'}


def adj_fem(low):
    if low in NOT_ADJ or len(low) < 4:
        return None
    if low in ADJ_OJ:
        return low[:-2] + 'ая'
    if low.endswith('ый'):
        return low[:-2] + 'ая'
    if low.endswith('ий'):
        stem = low[:-2]
        if stem[-1] in 'кгхжшщч':
            return stem + 'ая'
        if stem[-1] == 'н':
            return stem + 'яя'
    return None


def ins_fem(low):
    """«целым» → «целой» (вернулся целым), «великим» → «великой»."""
    if len(low) < 5:
        return None
    if low.endswith('ым'):
        return low[:-2] + 'ой'
    if low.endswith('им'):
        stem = low[:-2]
        if stem[-1] in 'кгхжшщч':
            return stem + 'ой'
        if stem[-1] == 'н':
            return stem + 'ей'
    return None


PRON_FEM = {
    'nom': {'этот': 'эта', 'тот': 'та', 'наш': 'наша', 'ваш': 'ваша', 'мой': 'моя', 'твой': 'твоя', 'свой': 'своя',
            'сам': 'сама', 'один': 'одна', 'какой-то': 'какая-то', 'такой': 'такая', 'какой': 'какая', 'весь': 'вся',
            'чёртов': 'чёртова', 'чертов': 'чертова'},
    'acc': {'этого': 'эту', 'того': 'ту', 'моего': 'мою', 'твоего': 'твою', 'нашего': 'нашу', 'вашего': 'вашу',
            'своего': 'свою', 'самого': 'саму', 'такого': 'такую', 'всего': 'всю'},
    'gen': {'этого': 'этой', 'того': 'той', 'моего': 'моей', 'твоего': 'твоей', 'нашего': 'нашей', 'вашего': 'вашей',
            'своего': 'своей', 'самого': 'самой', 'такого': 'такой', 'всего': 'всей'},
    'dat': {'этому': 'этой', 'тому': 'той', 'моему': 'моей', 'твоему': 'твоей', 'нашему': 'нашей', 'вашему': 'вашей',
            'своему': 'своей', 'самому': 'самой', 'такому': 'такой'},
    'prep': {'этом': 'этой', 'том': 'той', 'моём': 'моей', 'моем': 'моей', 'твоём': 'твоей', 'твоем': 'твоей',
             'нашем': 'нашей', 'вашем': 'вашей', 'своём': 'своей', 'своем': 'своей', 'самом': 'самой', 'таком': 'такой'},
    'ins': {'этим': 'этой', 'тем': 'той', 'моим': 'моей', 'твоим': 'твоей', 'нашим': 'нашей', 'вашим': 'вашей',
            'своим': 'своей', 'самим': 'самой', 'таким': 'такой'},
}


def mod_fem(low, case):
    """Слово при «Серогривом» в том же падеже → женский род: «этого юного» → «эту юную»."""
    if not low or not case:
        return None
    if low in PRON_FEM.get(case, {}):
        return PRON_FEM[case][low]
    if case == 'nom':
        return adj_fem(low)
    if len(low) < 5:
        return None
    soft = low[-4:-3] in 'нж' and low.endswith(('его', 'ему', 'ем', 'им')) and not low.endswith(('щего', 'щему', 'щем', 'щим'))
    tab = {'acc': (('ого', 'ую'), ('его', 'юю' if soft else 'ую')), 'gen': (('ого', 'ой'), ('его', 'ей')),
           'dat': (('ому', 'ой'), ('ему', 'ей')), 'prep': (('ом', 'ой'), ('ем', 'ей')),
           'ins': (('ым', 'ой'), ('им', 'ей' if soft else 'ой'))}[case]
    for end, rep in tab:
        if low.endswith(end):
            st = low[:-len(end)]
            if case == 'acc' and end == 'его' and st[-1:] in 'жшчщ':
                rep = 'ую'
            if case == 'gen' and end == 'его' and st[-1:] in 'жшчщ':
                rep = 'ей'
            return st + rep
    return None


def verb_fem(w, low):
    if low in NOT_VERB2 or low in SHORT2:
        return None
    for a, b in (('шёл', 'шла'), ('шел', 'шла'), ('вёл', 'вела'), ('вел', 'вела'), ('рёл', 'рла')):
        if low.endswith(a) and len(low) > len(a) + 1:
            return low[:-len(a)] + b
    f = род._fem_word(w)
    if f == w or low in ('один', 'сам') or low in род._SHORT:
        return None
    return f.lower()


def short_fem(low):
    if low in SHORT2:
        return SHORT2[low]
    if low in род._SHORT and low not in ('один', 'готовый', 'уставший'):
        return род._SHORT[low]
    return None


def keep_case(src, out):
    if src[:1].isupper():
        return out[:1].upper() + out[1:]
    return out


def is_2sg_verb(low):
    return low.endswith(('ешь', 'ишь', 'ёшь', 'ешься', 'ишься', 'ёшься')) and len(low) > 4


def adj_run_ok(lows, n):
    """Прилагательное — сказуемое о человеке, а не при чужом существительном: смотрим, что после цепочки
    прилагательных. «ты дерзкий», «ты дерзкий дикарь», «ты сильный в бою» — да; «ты хороший человек»,
    «ты увидишь истинный смысл» — нет (там слово мужского рода и так годится)."""
    k = n + 1
    while k < len(lows) and (adj_fem(lows[k]) or lows[k] == 'и'):
        k += 1
    if k >= len(lows):
        return True
    nxt = lows[k]
    if nxt in NOUN or nxt in COMMON or nxt in ('же', 'ли', 'ведь', 'уж', 'а', 'ты', 'да', 'ещё', 'еще'):
        return True
    if nxt in PREP_AFTER and lows[n] not in ('такой', 'какой'):
        return True
    return False


def first_word(lows, s):
    k = s + 1
    while k < len(lows) and lows[k] in ('же', 'ведь', 'ли', 'уж', 'и', 'ещё', 'еще', 'опять', 'снова', 'всегда', 'тоже'):
        k += 1
    return k


def chain(ms, lows, s, repl, kinds):
    """Слова после подлежащего (ты / Серогривый) — до другого подлежащего или глагола «-шь»."""
    last_conv = None
    verb_seen = False
    blocked = False      # между «ты» и прилагательным встретилось чужое слово («ты вроде человек разумный»)
    for n in range(s + 1, len(lows)):
        lw = lows[n]
        w = ms[n].group(0)
        if lw in COPULA2:
            last_conv = n
            continue
        if lw in ('будешь', 'был', 'была') and last_conv is None:
            pass
        if lw in STOP or (is_2sg_verb(lw) and lw != 'будешь'):
            break
        if lw == 'что' and not (n > 0 and lows[n - 1] == 'только'):
            break
        if n in repl:
            last_conv = n
            continue
        if w[:1].isupper():
            continue                  # имя собственное посреди фразы: «Стрел», «Деменисс»
        nxt = lows[n + 1] if n + 1 < len(lows) else ''
        if lw in NOUN_INS and last_conv is not None and last_conv >= n - 2:
            repl[n] = NOUN_INS[lw]
            kinds.add('сущ')
            last_conv = n
            continue
        if lw in NOUN and not (lw in NOUN_ADJ and nxt and nxt not in PARTICLE):
            repl[n] = NOUN[lw]
            kinds.add('сущ-?' if lw in NOUN_UNSURE else 'сущ')
            last_conv = n
            continue
        v = verb_fem(w, lw)
        if v:
            repl[n] = v
            kinds.add('глагол')
            last_conv = n
            if lw not in ('был', 'стал', 'казался', 'оказался', 'остался', 'выглядел', 'становился'):
                verb_seen = True
            continue
        sf = short_fem(lw)
        if sf:
            repl[n] = sf
            kinds.add('кратк')
            last_conv = n
            continue
        if lw == 'какой' and nxt == 'то':
            repl[n] = 'какая'
            kinds.add('прил')
            continue
        if lw == 'один' and n == first_word(lows, s):
            repl[n] = 'одна'
            kinds.add('кратк')
            last_conv = n
            continue
        a = adj_fem(lw)
        if a and not verb_seen and not blocked and not (lw.endswith(('щий', 'вший', 'шийся')) and n + 1 < len(lows)) and adj_run_ok(lows, n):
            repl[n] = a
            kinds.add('прил')
            last_conv = n
            continue
        if lw in ('первым', 'последним') and last_conv is not None:
            repl[n] = {'первым': 'первой', 'последним': 'последней'}[lw]
            kinds.add('прил')
            continue
        i = ins_fem(lw)
        if i and last_conv is not None and (last_conv == n - 1 or (last_conv == n - 2 and lows[n - 1] == 'и')):
            repl[n] = i
            kinds.add('прил')
            last_conv = n
            continue
        if lw == 'один' and not nxt:
            repl[n] = 'одна'
            kinds.add('кратк')
            continue
        if n not in repl and lw not in PARTICLE and lw not in ('вроде', 'то', 'сейчас', 'теперь', 'тут',
                                                             'здесь', 'сегодня', 'всегда', 'иногда', 'уже') \
                and not lw.endswith(('о', 'ее')):
            blocked = True


def before(ms, lows, s, repl, kinds):
    """«Какой же ты неотесанный», «Неужели сам ты…», «Прав ты», «Не мог бы ты…», «Видел ли ты…»."""
    n = s - 1
    while n >= 0 and lows[n] in ('же', 'ведь', 'ли', 'уж', 'бы', 'ж', 'б') and s - n <= 3:
        n -= 1
    if n < 0 or s - n > 3:
        return
    lw = lows[n]
    if set(lows[:n]) & {'он', 'она', 'оно', 'они', 'я', 'мы'}:
        return            # «он был вылитый ты» — о нём, не о героине (15.12.2026)
    v = verb_fem(ms[n].group(0), lw)
    if v and not (ms[n].group(0)[:1].isupper() and n > 0):
        repl[n] = v
        kinds.add('глагол')
        # «Сам не знал бы ты» / «и сам бы ты» — редкость; «не» перед глаголом оставляем
        return
    after = lows[s + 1] if s + 1 < len(lows) else ''
    if adj_fem(lw) and lw not in ('такой', 'какой') and (not after or after in NOUN or after in COMMON):
        repl[n] = adj_fem(lw)
        kinds.add('прил')
        return
    if lw in ('такой', 'какой', 'сам'):
        repl[n] = {'такой': 'такая', 'какой': 'какая', 'сам': 'сама'}[lw]
        kinds.add('прил')
    elif short_fem(lw):
        repl[n] = short_fem(lw)
        kinds.add('кратк')


def convert(text):
    """→ (новый текст, [что поменяли], набор видов замен)."""
    parts = re.split(r'([.!?;:—–…]+|,)', text)
    all_low = {m.group(0).lower() for m in WORD.finditer(text)}
    has_second = bool(all_low & SECOND)
    has_third = bool(all_low & THIRD)
    changes, kinds = [], set()
    vocative = False
    prev_ty_verb = False
    seg_repl = {}
    for i in range(0, len(parts), 2):
        seg = parts[i]
        ms = list(WORD.finditer(seg))
        lows = [m.group(0).lower() for m in ms]
        repl = {}
        grey_subj = None
        for n, lw in enumerate(lows):
            prev = lows[n - 1] if n > 0 else ''
            g = None
            if lw in GREY_FIXED:
                g = GREY_FIXED[lw]
            elif lw == 'серогривого':
                k = n - 1
                while k >= 0 and (mod_fem(lows[k], 'acc') or lows[k] in ('господина', 'её', 'ее', 'их')):
                    k -= 1
                if (k >= 0 and lows[k] in GENERIC) or (k + 1 < n and lows[k + 1] in GENERIC):
                    continue
                gen = (k >= 0 and (lows[k] in PREP_GEN or lows[k].endswith(NOUN_END))) or EN_POSS[0]
                g = 'серогривой' if gen else 'серогривую'
                kinds.add('серогрив-падеж')
            elif lw == 'серогривым' and (prev in PREP_INS or prev == 'господином' or mod_fem(prev, 'ins')):
                g = 'серогривой'
            if not g:
                continue
            repl[n] = g
            kinds.add('серогрив')
            case = {'серогривый': 'nom', 'серогривому': 'dat', 'серогривом': 'prep', 'серогривым': 'ins'}.get(lw)
            if lw == 'серогривого':
                case = 'gen' if g == 'серогривой' else 'acc'
            k = n - 1
            while k >= 0:
                if lows[k] in LORD:
                    repl[k] = LORD[lows[k]]
                elif lows[k] == 'господина':
                    repl[k] = 'госпожи' if case == 'gen' else 'госпожу'
                elif mod_fem(lows[k], case):
                    repl[k] = mod_fem(lows[k], case)
                elif lows[k] in ('её', 'ее', 'их', 'и'):
                    pass
                else:
                    break
                k -= 1
            if lw == 'серогривый':
                grey_subj = n
                if len([x for x in lows if x not in VOC_LEAD]) == 1:
                    vocative = True
                for b in range(max(0, n - 3), n):
                    v = verb_fem(ms[b].group(0), lows[b]) or short_fem(lows[b])   # «Тебе нужен Серогривый?»
                    if v:
                        repl[b] = v
                        kinds.add('глагол')
        starts = [n for n, lw in enumerate(lows) if lw == 'ты']
        if grey_subj is not None:
            starts.append(grey_subj)
        for s in starts:
            chain(ms, lows, s, repl, kinds)
            if lows[s] == 'ты':
                before(ms, lows, s, repl, kinds)
        # «уйдёшь отсюда живым», «вернёшься целым», «тебе не уйти живым»
        if not (set(lows) & {'я', 'мы', 'он', 'она', 'они', 'никто', 'кто', 'вы', 'вас', 'вам'}):
            for n, lw in enumerate(lows):
                # «мой сын вернулся целым» — глагол прошедшего о другом, не трогать
                if any(k not in repl and lows[k].endswith(('л', 'лся')) and len(lows[k]) > 3 for k in range(n)):
                    continue
                if lw in PRED_INS and n not in repl and (
                        any(is_2sg_verb(x) for x in lows[:n]) or set(lows[:n]) & {'ты', 'тебе', 'тебя'}):
                    repl[n] = {'победителем': 'победительницей'}.get(lw) or ins_fem(lw)
                    kinds.add('прил')
        # обращение: «…, дикарь!», «Эй, парень», «Трус!»
        core = [n for n, lw in enumerate(lows) if lw not in VOC_LEAD]
        dash_before = i > 0 and parts[i - 1].strip() in ('—', '–')
        if not repl and 'я' not in lows and not dash_before and 1 <= len(core) <= 2 and lows[core[-1]] in NOUN \
                and (len(core) == 1 or adj_fem(lows[core[0]])) \
                and (has_second or (not has_third and text.rstrip().endswith('!'))):
            n = core[-1]
            repl[n] = NOUN[lows[n]]
            kinds.add('сущ-?' if lows[n] in NOUN_UNSURE else 'сущ')
            if len(core) == 2 and adj_fem(lows[core[0]]):
                repl[core[0]] = adj_fem(lows[core[0]])
            for n2, lw in enumerate(lows):
                if lw in VOC_LEAD and adj_fem(lw):
                    repl[n2] = adj_fem(lw)
                elif lw == 'мой':
                    repl[n2] = 'моя'
            vocative = True
        if not repl and prev_ty_verb and ms and not (set(lows) & STOP) and 'ты' not in lows:
            v = verb_fem(ms[0].group(0), lows[0])
            if v and not ms[0].group(0)[:1].isupper():
                repl[0] = v
                kinds.add('глагол')
        prev_ty_verb = 'ты' in lows and any(род._fem_word(ms[n].group(0)) != ms[n].group(0) for n in repl) \
            or (prev_ty_verb and 0 in repl)
        seg_repl[i] = (ms, lows, repl)
    # при обращении — глагол в начале соседней части без подлежащего: «Перешёл черту, незнакомец. Перешёл!»
    if vocative:
        for i, (ms, lows, repl) in seg_repl.items():
            if ms and not repl and not (set(lows) & STOP) and 'ты' not in lows:
                f = 0
                while f < len(lows) - 1 and lows[f] in ('ну', 'и', 'а', 'вот', 'же', 'опять', 'снова', 'уже', 'ещё', 'еще', 'так'):
                    f += 1
                v = verb_fem(ms[f].group(0), lows[f])
                if v and (f == 0 or not ms[f].group(0)[:1].isupper()):
                    repl[f] = v
                    kinds.add('глагол')
    for i, (ms, lows, repl) in seg_repl.items():
        if not repl:
            continue
        seg = parts[i]
        out, pos = [], 0
        for n, m in enumerate(ms):
            out.append(seg[pos:m.start()])
            w = m.group(0)
            if n in repl:
                nw = keep_case(w, repl[n])
                if nw != w:
                    changes.append('%s→%s' % (w, nw))
                w = nw
            out.append(w)
            pos = m.end()
        out.append(seg[pos:])
        parts[i] = ''.join(out)
    return ''.join(parts), changes, kinds


# правки руками там, где правила не справились
MANUAL = {
    'oongkastory_9000_dlc_npc_01_00307': 'Эта помощь стала возможной благодаря тому, чему ты научилась и что осознала.',
    'questdialog_main_00261': 'Эта Серогривая... а она и впрямь сильна.',
}

SCENE_RE = re.compile(r'^(.*?)_(?:npc_\d+_|player_|narration_|globalgametrack_|\d\d_npc_\d+_)?\d+$')


def scene_of(key):
    m = re.match(r'^(questdialog_[a-z_]+?)_(\d+)$', key)
    if m:
        return ('q', m.group(1), int(m.group(2)))
    m = SCENE_RE.match(key)
    return ('s', m.group(1) if m else key, 0)


def main():
    rows = B.read_tsv(B.LIST)
    fix = {}
    tp = os.path.join(HERE, 'текст-правки.tsv')
    for r in csv.DictReader(open(tp, encoding='utf-8'), delimiter='\t'):
        fix[(r['голос'], r['ключ'])] = r['текст']
    hero_scenes, damian_scenes = set(), set()
    hero_q = collections.defaultdict(list)
    for r in rows:
        kind, sc, num = scene_of(r['ключ'])
        if r['голос'] in HEROES:
            if kind == 'q':
                hero_q[sc].append(num)
            else:
                hero_scenes.add(sc)
        elif r['голос'] == 'unique_damian' and '_player_' in r['ключ']:
            damian_scenes.add(sc)
    for sc in hero_q:
        hero_q[sc].sort()

    SKIP_KEYS = ('questdialog_main_51601', 'questdialog_pywel_demeniss_02027', 'questdialog_hello_00725',
                 'questdialog_pywel_cd_02135', 'questdialog_contents_03264', 'node_kwe_skoghornvillage_0150')

    def who(key):
        if key.startswith(SKIP_KEYS):
            return 'пропуск (обобщённое «ты»)'
        if key.startswith('aidialog'):
            return 'к герою (фон)'
        kind, sc, num = scene_of(key)
        if kind == 'q':
            import bisect
            lst = hero_q.get(sc, [])
            i = bisect.bisect_left(lst, num)
            near = [abs(lst[j] - num) for j in (i - 1, i) if 0 <= j < len(lst)]
            return 'к герою' if near and min(near) <= 6 else 'проверить'
        if sc in damian_scenes and sc not in hero_scenes:
            return 'пропуск (Дамиан)'
        if key.startswith('memory_') and sc not in hero_scenes:
            return 'пропуск (воспоминание)'
        if sc in hero_scenes or sc.startswith(('kliffstory', 'oongkastory')):
            return 'к герою'
        return 'проверить'

    os.makedirs(OUT, exist_ok=True)
    stat = collections.Counter()
    out = []
    for r in rows:
        if r['голос'] in HEROES:
            continue
        t = fix.get((r['голос'], r['ключ']), r['текст'])
        if not t or t == '-':
            continue
        if r['ключ'] in MANUAL:
            t2 = MANUAL[r['ключ']]
            stat['к герою (вручную)'] += 1
            out.append([r['голос'], r['ключ'], 'к герою (вручную)', 'вручную', t, t2, r.get('английский', '')])
            continue
        EN_POSS[0] = bool(re.search(r"greymane's|of the greymane", r.get('английский', ''), re.I))
        new, ch, kinds = convert(t)
        if not ch:
            continue
        w = who(r['ключ'])
        if w == 'проверить' and 'серогрив' in kinds:
            w = 'к герою'
        if w == 'проверить' and re.search(r"\byou", r.get('английский', ''), re.I):
            w = 'проверить (в англ. you)'
        if kinds & {'сущ-?', 'серогрив-падеж'} and w.startswith('к герою'):
            w += ', слово проверить'
        stat[w] += 1
        out.append([r['голос'], r['ключ'], w, ', '.join(ch), t, new, r.get('английский', '')])
    out.sort(key=lambda x: (x[2], x[4]))
    with open(os.path.join(OUT, 'кандидаты.tsv'), 'w', encoding='utf-8', newline='') as f:
        wr = csv.writer(f, delimiter='\t')
        wr.writerow(['голос', 'ключ', 'кому', 'замены', 'было', 'стало', 'английский'])
        wr.writerows(out)
    lines = ['реплик NPC с заменами: %d (уникальных текстов %d)' % (len(out), len({x[4] for x in out}))]
    for k, v in stat.most_common():
        lines.append('  %s: %d' % (k, v))
    open(os.path.join(OUT, 'итог.txt'), 'w', encoding='utf-8-sig').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--тест':
        for t in sys.argv[2:]:
            print(convert(t))
    else:
        main()
