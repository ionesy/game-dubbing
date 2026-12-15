# -*- coding: utf-8 -*-
"""Полный дубляж Crimson Desert: все реплики голосом их персонажа (F5-TTS Russian).

Включается и выключается вручную (ярлыки «Дубляж — старт» / «Дубляж — стоп»).
- Продолжает с места остановки: готовые реплики пропускает.
- Запущена игра (CrimsonDesert.exe) — выгружает модель из видеокарты и ждёт.
- Стоп: файл дубляж-готово\\СТОП (ярлык «Дубляж — стоп») или просто закрыть окно.
Образец голоса (с 27.11.2026) — английский оригинал этой же реплики, из него берётся
интонация; дубль подбирается по высоте голоса, концу фразы и распознаванию (dub_line,
правила — подбор.py, пробы — план.md «Образец по реплике»). Запасной — общий образец
персонажа (чистый_образец.py). Длина фразы — как у реплики в игре с запасом.
Проба: DUB_DONE=<папка> DUB_KEYS=<ключ,ключ> — только эти реплики и в другую папку.
Результат: дубляж-готово\\<голос>\\<ключ>.ogg, ход — прогресс.txt, журнал.txt.
"""
import contextlib
import csv
import ctypes
import glob
import io
import os
import re
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))

import numpy as np          # noqa: E402
import psutil               # noqa: E402
import soundfile as sf      # noqa: E402
import torch                # noqa: E402
import torchaudio           # noqa: E402


def _load(path, *a, **k):
    # torchcodec на Windows без DLL FFmpeg не работает — читаем WAV сами
    data, sr = sf.read(str(path), dtype='float32', always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _load

import pycrfsuite           # noqa: E402

import tempfile                 # noqa: E402
ASCII_TMP = os.path.join(tempfile.gettempdir(), 'cd-voice-tmp')   # латиница: pycrfsuite не открывает кириллицу


class _Tagger(pycrfsuite.Tagger):
    # pycrfsuite (внутри RUAccent) не открывает пути с кириллицей
    def open(self, path, *a, **k):
        if not str(path).isascii():
            import shutil
            os.makedirs(ASCII_TMP, exist_ok=True)
            dst = os.path.join(ASCII_TMP, os.path.basename(path))
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(path):
                shutil.copyfile(path, dst)
            path = dst
        return super().open(path, *a, **k)


pycrfsuite.Tagger = _Tagger

import архив as A                               # noqa: E402
from образцы_голосов import VGM, TMP            # noqa: E402
from сопоставить import load_lines              # noqa: E402
from чистый_образец import build_ref            # noqa: E402

GAME_EXE = ('crimsondesert.exe', 'cs2.exe')   # видеокарта — игре (CS2 добавлен 27.11.2026)
DONE = os.environ.get('DUB_DONE') or os.path.join(ROOT, 'дубляж-готово')   # DUB_DONE — для пробы в другую папку
REFS_MAIN = os.path.join(ROOT, 'дубляж-образцы')
# у DLC свои образцы: один номер голоса в игре и DLC бывает разными людьми
# (nhm_adult_citizen_4: в игре мужчина 133–155 Гц, в DLC женщина/ребёнок 209–339 Гц, 27.11.2026)
REFS = REFS_MAIN + ('-dlc' if A.DLC else '')
STOP = os.path.join(DONE, 'СТОП')
LOG = os.path.join(DONE, 'журнал.txt')
PROGRESS = os.path.join(DONE, 'прогресс.txt')
CKPT = os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base_v4_winter', 'model_212000.safetensors')
VOCAB = os.path.join(ROOT, 'голоса', 'f5-ru', 'F5TTS_v1_Base', 'vocab.txt')
GAME_CHECK_EVERY = 10       # реплик между проверками, не запущена ли игра
MEM_GROWTH_GB = 4.0         # память выросла сильнее после первой реплики — перезапуск
RESTART_CODE = 3
DUB_LOAD = float(os.environ.get('DUB_LOAD', '1'))
LIMIT = int(os.environ.get('DUB_LIMIT', '0'))   # для пробы: остановиться после N реплик
_keys = os.environ.get('DUB_KEYS', '')
if _keys.startswith('@'):           # @файл — список длиннее предела переменной Windows (32 тыс. знаков), 03.12.2026
    _keys = open(_keys[1:], encoding='utf-8').read().replace('\n', ',')
ONLY = set(filter(None, (k.strip() for k in _keys.split(','))))   # для пробы: только эти ключи
PICK_LOG = os.path.join(DONE, 'подбор.tsv')   # какой дубль взят у каждой реплики и почему
# Женская версия героев (10.12.2026, Anatoly выбрал голос Дамиан): DUB_VOICES — только эти голоса,
# DUB_FEMALE_DONOR — образец-донор для всех их реплик, текст в женском роде, проверки высоты нет.
VOICES_ONLY = set(filter(None, (v.strip() for v in os.environ.get('DUB_VOICES', '').split(','))))
FEMALE_DONOR = os.environ.get('DUB_FEMALE_DONOR', '')


def log(msg):
    line = time.strftime('%d.%m %H:%M:%S ') + msg
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def title(text):
    ctypes.windll.kernel32.SetConsoleTitleW(text)


def game_running():
    for p in psutil.process_iter(['name']):
        if (p.info['name'] or '').lower() in GAME_EXE:
            return True
    return False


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


def wem_seconds(entry):
    """Длина реплики в игре: метаданные .wem через vgmstream, без декодирования."""
    os.makedirs(TMP, exist_ok=True)
    src = os.path.join(TMP, 'g.wem')
    with open(src, 'wb') as f:
        f.write(A.read_file(entry))
    out = subprocess.run([VGM, '-m', src], capture_output=True, text=True, encoding='utf-8',
                         errors='replace').stdout
    sr = re.search(r'sample rate:\s*(\d+)', out)
    n = re.search(r'stream total samples:\s*(\d+)', out)
    return int(n.group(1)) / int(sr.group(1)) if sr and n else None


def target_seconds(game_sec, text):
    # запас, чтобы конец фразы не обрубало (проверено на пробах 18.11.2026)
    letters = sum(c.isalpha() for c in text)
    pauses = text.count('...') + text.count('…')
    # 14 букв/с оказалось мало: у Клиффа «человек» съело на 14,7 букв/с —
    # живая русская речь ~12–13 букв/с, берём 12,5 (поправка 19.11.2026)
    need = max(game_sec * 1.1, game_sec + 0.5 * pauses, letters / LETTERS_PER_SEC + 0.6 * pauses)
    # и не больше, чем нужно медленной речи: лишнее время модель заполняет
    # английским бормотанием из образца (Клифф «...Да. Всё так» — 8,5 с в игре
    # на 45 букв, 19.11.2026)
    return min(need, max_seconds(letters, pauses))


def max_seconds(letters, pauses):
    return max(letters / _slow[0] + 0.6 * pauses + 0.4, 0.8)


LETTERS_PER_SEC = 12.5      # быстрее не говорим — иначе глотает звуки
SLOW_LETTERS_PER_SEC = 9.0  # медленнее не тянем — иначе лишнее заполняет мусором
# Голоса, которые в оригинале говорят нарочито медленно: свой предел (Antumbra Archon —
# «Возвращайся в объятья пустоты» в оригинале 6,5 с, у нас было 3,2 с; Anatoly 01.12.2026)
SLOW_VOICES = {}    # Antumbra 6,0 — хуже: лишнее время модель заполнила месивом (Anatoly 02.12.2026)
_slow = [SLOW_LETTERS_PER_SEC]     # предел текущего голоса, ставит main()


def trim(wav, sr, thr=0.01, pad=0.08):
    idx = np.where(np.abs(wav) > thr)[0]
    if not len(idx):
        return wav
    a = max(idx[0] - int(pad * sr), 0)
    b = min(idx[-1] + int(pad * sr), len(wav))
    return wav[a:b]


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


def private_gb():
    return psutil.Process().memory_info().private / 2**30


class Model:
    def __init__(self):
        self.tts = None

    def load(self):
        if self.tts is None:
            from f5_tts.api import F5TTS
            t = time.time()
            self.tts = F5TTS(model='F5TTS_v1_Base', ckpt_file=CKPT, vocab_file=VOCAB, device='cuda')
            log('модель загружена за %.0f с' % (time.time() - t))
        return self.tts

    def free(self):
        if self.tts is not None:
            self.tts = None
            import gc
            gc.collect()
            torch.cuda.empty_cache()
            log('модель выгружена из видеокарты')


SILENT_PEAK = 0.03     # тише — пустой дубль (02.12.2026)
MARGIN = 0.25          # с — отдельный дубль «с запасом» (горожанка 14 «годится» — именно он)
Q_TAKES = 6            # вопросы: столько чистых дублей сравниваем по мелодии с оригиналом (03.12.2026)
# строгий подбор (строгий.py, 12.12.2026): текст образца по звуку оригинала, замеры большой проверки на каждом дубле
STRICT = os.environ.get('DUB_STRICT') == '1'
_STRICT = [None]
# «Тот же голос» (Anatoly 12.12.2026: правка не должна менять голос): образец и вид дубля — как у нынешнего
# (из подбор.tsv основной папки), меняются только seed; берём дубль с тембром не дальше KEEP_SIM от нынешнего.
# DUB_KEEP_GOAL: «металл» — самый естественный (DNSMOS), иначе — самый похожий на нынешний (правка текста).
KEEP = os.environ.get('DUB_KEEP_VOICE') == '1'
KEEP_GOAL = os.environ.get('DUB_KEEP_GOAL', '')
KEEP_SIM = float(os.environ.get('DUB_KEEP_SIM', '0.85'))
KEEP_SEEDS = (7, 123, 2024, 777, 5, 9, 300, 11)
KEEP_FROM = os.path.join(ROOT, 'дубляж-готово')


def current_pick(v, key):
    """(вид, seed, запас) дубля, который сейчас в основной папке, по её подбор.tsv."""
    import re
    got = None
    with open(os.path.join(KEEP_FROM, 'подбор.tsv'), encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\n').split('\t')
            if len(p) >= 3 and p[0] == v and p[1] == key:
                m = re.search(r'→(\w+)/(\d+)(\+запас)?', p[2])
                if m:
                    got = (m.group(1), int(m.group(2)), MARGIN if m.group(3) else 0)
    return got
MULTS = (1.0, 1.15, 1.3)
LINE_MAX_SEC = 11.0    # длиннее — F5 обрезает образец до 12 с, текст образца разойдётся со звуком
LINE_MIN_SEC = 0.8     # короче — образцу не на чем держаться
# Общий образец даёт ровную, вялую интонацию (Anatoly 27.11.2026: 26, 52, 53, 56 «интонация
# слабая», 54 — вместо женского/детского крика взрослый мужчина) — берём его, только если
# дубли по реплике заметно хуже, а не «чуть выше оригинала».
PERSONA_PENALTY = 0.35
OVERRIDES = os.path.join(HERE, 'голоса-правки.tsv')


def load_overrides():
    """голос → образец-донор (решения Anatoly на слух). Строка: голос<TAB>донор<TAB>пояснение;
    донор — «голос:<голос>» (общий образец того голоса) или «реплика:<голос>/<ключ>»
    (английский оригинал той реплики — когда хорош именно он)."""
    out = {}
    if os.path.exists(OVERRIDES):
        for line in open(OVERRIDES, encoding='utf-8').read().splitlines():
            if line.strip() and not line.startswith('#'):
                p = line.split('\t')
                out[p[0]] = p[1]
    return out


FEMALE_LIST = os.path.join(HERE, 'женские-голоса.txt')


def female_voices():
    if not os.path.exists(FEMALE_LIST):
        return set()
    return {l.strip() for l in open(FEMALE_LIST, encoding='utf-8') if l.strip() and not l.startswith('#')}


# Правки огрехов официального перевода (überhaupt, Rana glubokaya…; одобрено Anatoly 02.12.2026):
# ключ<TAB>голос<TAB>текст<TAB>почему. Текст «-» — не озвучивать (в игре остаётся английский звук).
TEXT_FIX_FILE = os.path.join(HERE, 'текст-правки.tsv')


def load_text_fix():
    if not os.path.exists(TEXT_FIX_FILE):
        return {}
    return {(r['ключ'], r['голос']): r['текст']
            for r in csv.DictReader(open(TEXT_FIX_FILE, encoding='utf-8'), delimiter='\t')}


TEXT_FIX = load_text_fix()
# Пилот «перевод с английского под речь» (12.12.2026): DUB_TEXT_EXTRA=<tsv с той же шапкой> — поверх текст-правок
if os.environ.get('DUB_TEXT_EXTRA'):
    TEXT_FIX.update({(r['ключ'], r['голос']): r['текст'] for r in
                     csv.DictReader(open(os.environ['DUB_TEXT_EXTRA'], encoding='utf-8'), delimiter='\t')})


def src_text(r):
    """Русский текст реплики с учётом текст-правки.tsv."""
    return TEXT_FIX.get((r['ключ'], r['голос']), r['текст'])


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


def ru_text(r, female):
    """Текст реплики для озвучки: чистка + женский род для женщин (род.py, 27.11.2026) + ё (yo_fix, 10.12.2026)."""
    t = yo_fix(clean_ru(src_text(r)))
    if r.get('пол') == 'ж' or r['голос'] in female:
        from род import fem
        t = fem(t)
    return t


def donor_ref(spec, en, by_stem, kit=None):
    """(путь к wav, текст) образца-донора. «низкая» — свой голос, самая низкая спокойная фраза
    персонажа (Anatoly 27.11.2026: 04, 11, 20, 50 — «мягче, женственнее», вариант B)."""
    from образцы_голосов import decode
    from образец_f5 import clean_en
    if spec == 'низкая':
        return kit.lowest()
    # доноры — всегда из основной игры (и при озвучке DLC)
    kind, val = spec.split(':', 1)
    if kind == 'файл':
        # готовый образец в дубляж-образцы\_доноры\<имя>.wav + .txt — например, удачная русская
        # реплика самого персонажа (Antumbra: тембр фразы 4, Anatoly 02.12.2026)
        p = os.path.join(REFS_MAIN, '_доноры', val)
        return p + '.wav', open(p + '.txt', encoding='utf-8').read().strip()
    if kind == 'голос':
        d = os.path.join(REFS_MAIN, val)
        return os.path.join(d, 'ref.wav'), open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()
    v, k = val.split('/', 1)
    d = os.path.join(REFS_MAIN, '_доноры')
    os.makedirs(d, exist_ok=True)
    p, tp = os.path.join(d, '%s_%s.wav' % (v, k)), os.path.join(d, '%s_%s.txt' % (v, k))
    if not (os.path.exists(p) and os.path.exists(tp)):
        main_en = load_lines('0020')
        files, _ = A.read_pamt('0006')
        bs = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
        decode(bs[(v + '_' + k).lower()], p)
        with open(tp, 'w', encoding='utf-8') as w:
            w.write(clean_en(main_en[k][1]))
    return p, open(tp, encoding='utf-8').read().strip()


class Kit:
    """Всё про голос персонажа для подбора дубля (кэш в дубляж-образцы\\<голос>\\):
    обычная высота голоса, спокойная фраза для склейки, громкие фразы для криков."""

    def __init__(self, v, rows_v, en, by_stem):
        self.v, self.rows, self.en, self.by_stem = v, rows_v, en, by_stem
        self.d = os.path.join(REFS, v)
        os.makedirs(self.d, exist_ok=True)
        self._loud = None
        f = os.path.join(self.d, 'обычно.tsv')
        if not os.path.exists(f):
            self._build_calm(f)
        lines = open(f, encoding='utf-8').read().splitlines()
        self.f_spk = float(lines[0]) if lines else 0.0
        self.calm = None
        if len(lines) > 1 and os.path.exists(os.path.join(self.d, 'спокойная.wav')):
            self.calm = (os.path.join(self.d, 'спокойная.wav'), lines[1])

    def _clips(self, want, n, tag, min_len):
        from образцы_голосов import decode, wav_seconds
        from образец_f5 import clean_en
        import подбор as S
        from чистый_образец import rms
        got = []
        for r in self.rows:
            if r['ключ'] not in self.en:
                continue
            t = clean_en(self.en[r['ключ']][1])
            if not (t.endswith(want) and min_len <= len(t) <= 70 and '...' not in t and '…' not in t):
                continue
            e = self.by_stem.get((self.v + '_' + r['ключ']).lower())
            if not e:
                continue
            p = os.path.join(self.d, '%s%02d.wav' % (tag, len(got)))
            decode(e, p)
            if 1.5 <= wav_seconds(p) <= 4.5:
                got.append((p, t, S.f0_file(p), rms(p), wav_seconds(p)))
                if len(got) >= n:
                    break
            else:
                os.remove(p)
        return got

    def _build_calm(self, f):
        import shutil
        calm = self._clips('.', 12, '_c', 15)
        fs = [c[2] for c in calm if c[2]]
        f_spk = float(np.median(fs)) if fs else 0.0
        pool = sorted([c for c in calm if c[4] >= 2.5], key=lambda c: c[3])   # средней громкости
        text = ''
        if pool:
            c = pool[len(pool) // 2]
            shutil.copyfile(c[0], os.path.join(self.d, 'спокойная.wav'))
            text = c[1]
        for c in calm:
            os.remove(c[0])
        with open(f, 'w', encoding='utf-8') as w:
            w.write('%.1f\n%s\n' % (f_spk, text))

    def lowest(self):
        """Самая низкая спокойная фраза персонажа (2–6 с, с точкой) — мягкий образец."""
        w, t = os.path.join(self.d, 'низкая.wav'), os.path.join(self.d, 'низкая.txt')
        if not os.path.exists(w):
            import shutil
            from образцы_голосов import decode, wav_seconds
            from образец_f5 import clean_en
            import подбор as S
            got = []
            for r in self.rows:
                if r['ключ'] not in self.en:
                    continue
                txt = clean_en(self.en[r['ключ']][1])
                e = self.by_stem.get((self.v + '_' + r['ключ']).lower())
                if not (e and txt.endswith('.') and 15 <= len(txt) <= 80):
                    continue
                p = os.path.join(self.d, '_н%02d.wav' % len(got))
                decode(e, p)
                if 2 <= wav_seconds(p) <= 6:
                    got.append((S.f0_file(p) or 999, p, txt))
                else:
                    os.remove(p)
                if len(got) >= 15:
                    break
            got.sort()
            shutil.copyfile(got[0][1], w)
            with open(t, 'w', encoding='utf-8') as f:
                f.write(got[0][2])
            for _, p, _ in got:
                os.remove(p)
        return w, open(t, encoding='utf-8').read().strip()

    def loud(self, f_orig):
        """Громкая фраза персонажа посередине (в полутонах) между обычным голосом и криком —
        образец для крика (Клифф «В атаку!», вариант B, Anatoly 27.11.2026)."""
        if self._loud is None:
            f = os.path.join(self.d, 'громкие.tsv')
            if not os.path.exists(f):
                got = self._clips('!', 40, 'громкая', 10)
                with open(f, 'w', encoding='utf-8') as w:
                    for p, t, f0, _, _ in got:
                        w.write('%s\t%.1f\t%s\n' % (os.path.basename(p), f0, t))
            self._loud = []
            for line in open(f, encoding='utf-8').read().splitlines():
                n, f0, t = line.split('\t', 2)
                if float(f0):
                    self._loud.append((os.path.join(self.d, n), t, float(f0)))
        if not self._loud or not self.f_spk:
            return None
        mid = (f_orig * self.f_spk) ** 0.5
        return min(self._loud, key=lambda c: abs(np.log(c[2] / mid)))


def glue(a, b, dst):
    """Склейка образцов: a + 0,25 с тишины + b, 48 кГц моно."""
    from math import gcd
    from scipy.signal import resample_poly
    parts = []
    for p in (a, b):
        w, sr = sf.read(p, dtype='float32', always_2d=True)
        w = w.mean(axis=1)
        if sr != 48000:
            g = gcd(sr, 48000)
            w = resample_poly(w, 48000 // g, sr // g).astype('float32')
        parts.append(w)
    sf.write(dst, np.concatenate([parts[0], np.zeros(12000, 'float32'), parts[1]]), 48000)


# F5 кладёт обработанный образец во временный wav (%TEMP%\tmp*.wav) и держит его в кэше, но не удаляет.
# Образец «реплика»/«склейка» свой у каждой фразы — за 5 дней набралось 111 тыс. файлов, 28,5 ГБ
# на диске C (и рост памяти). Удаляем их перед следующей фразой (30.11.2026).
_TEMP_REFS = set()


def drop_temp_refs():
    import tempfile
    from f5_tts.infer import utils_infer as U
    tmp = os.path.normcase(os.path.abspath(tempfile.gettempdir()))
    for p in list(_TEMP_REFS):
        for h in [h for h, v in U._ref_audio_cache.items() if v == p]:
            U._ref_audio_cache.pop(h, None)
            U._ref_text_cache.pop(h, None)
        if os.path.normcase(os.path.dirname(os.path.abspath(p))) == tmp:
            try:
                os.remove(p)
            except OSError:
                pass
        _TEMP_REFS.discard(p)


def drop_old_temp():
    """Общие образцы (персонаж, донор, громкий) живут до выхода процесса — при перезапуске по памяти
    их файлы остаются. Новый запуск убирает tmp*.wav, оставшиеся от прошлых запусков."""
    import tempfile
    start = psutil.Process().create_time()
    for p in glob.glob(os.path.join(tempfile.gettempdir(), 'tmp*.wav')):
        try:
            if os.path.getmtime(p) < start:
                os.remove(p)
        except OSError:
            pass


def dub_line(tts, asr, kit, persona, e, key, en, text, stressed, donor=None, donor_high=False):
    """Подбор дубля (правила — подбор.py, пробы 25–27.11.2026). Вернёт (wav, sr, заметки)."""
    import подбор as S
    import проверка as P
    from образцы_голосов import decode, wav_seconds
    from образец_f5 import clean_en
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    from f5_tts.infer import utils_infer as U
    drop_temp_refs()    # образцы прошлой фразы
    quiet = lambda *a, **k: None    # noqa: E731
    os.makedirs(TMP, exist_ok=True)
    orig = os.path.join(TMP, 'orig.wav')
    game, en_text, f_orig = None, '', 0.0
    if e:
        decode(e, orig)
        game = wav_seconds(orig)
        f_orig = S.f0_file(orig)
    if key in en:
        en_text = clean_en(en[key][1])
    st, oi, ref_note = None, None, ''
    if STRICT:
        if _STRICT[0] is None:
            import строгий
            _STRICT[0] = строгий.Strict()
        st = _STRICT[0]
        en_text, changed = st.ref_text(kit.v, key, en_text)
        ref_note = ' образец по звуку: «%s»' % en_text if changed else ''
        oi = st.orig_info(P.load16(orig) if e else None)
    elif KEEP and en_text and os.environ.get('DUB_REF_HEARD', '1') == '1':
        # «тот же голос» тоже: текст образца — что реально сказано в оригинале, а не субтитр (13.12.2026:
        # субтитр «Cease! I yield…», а солдат говорит «It hurts! Just stop it!» — F5 у каждого нёс своё).
        # Голос не меняется: тот же звук образца и seed, правильнее только подпись к нему.
        if _STRICT[0] is None:
            import строгий
            _STRICT[0] = строгий.Strict()
        en_text, changed = _STRICT[0].ref_text(kit.v, key, en_text)
        ref_note = ' образец по звуку: «%s»' % en_text if changed else ''
    use_line = bool(game and en_text and any(c.isalpha() for c in en_text)
                    and LINE_MIN_SEC <= game <= LINE_MAX_SEC)
    shout = bool(kit.f_spk and f_orig > 1.6 * kit.f_spk)
    # порог: фраза 3 у 54 («Ничто не сделало бы меня счастливее», 229 Гц при обычных 150) — мужчина,
    # женская — свадьба 339 Гц; 1,35 раза оказалось мало, берём 1,8 и от 250 Гц (27.11.2026)
    if donor and donor_high and not (f_orig > max(250.0, 1.8 * kit.f_spk)):
        donor = None    # донор только для высоких реплик: остальные этот голос говорит сам (54, 27.11.2026)
    own = donor == 'реплика'
    if own:             # только голос самой реплики, выше обычного голоса персонажа можно (56, 27.11.2026)
        donor = None
    cands = []
    if donor:
        # голос персонажа звучит плохо при любом образце — берём чужой, указанный Anatoly
        cands = [('донор', 42, 0), ('донор', 7, 0), ('донор', 2024, 0)]
    elif use_line and own:
        cands = [('реплика', 42, 0), ('реплика', 42, MARGIN), ('реплика', 7, 0), ('реплика', 123, 0)]
    elif use_line:
        cands += [('реплика', 42, 0), ('реплика', 42, MARGIN)]
        if shout:
            cands += [('громкая', 7, 0), ('громкая', 42, 0)]     # seed 7 — вариант B, выбор Anatoly
        else:
            # seed 123 — солдатка «А почему я слышу об этом только сейчас?!»: 42 и 7 писклявые,
            # 123 — вариант D, выбор Anatoly 27.11.2026 (лучше склеек и сдвига тона)
            cands += [('реплика', 7, 0), ('реплика', 123, 0), ('склейка', 42, 0)]
    if not donor and not (own and use_line):
        cands.append(('персонаж', 42, 0))
    if use_line and not donor and not own:
        # общий образец тоже бывает писклявым (скан всех голосов 27.11.2026: 54 из 880 фраз ушли
        # в него, и он не проверялся — nom_adult_1 112→352 Гц), поэтому ещё два дубля по реплике
        cands += [('реплика', 2024, 0), ('реплика', 777, 0)]
    # вопрос: несколько чистых дублей, берём тот, чья мелодия ближе к оригиналу (проба «Вопросы»,
    # Anatoly 03.12.2026 выбрал «как оригинал»: первый чистый дубль часто звучал утвердительно)
    keep, cur_xv, takes, c_orig = None, None, [], None
    if KEEP:
        keep = current_pick(kit.v, key)
        if keep:
            if _STRICT[0] is None:
                import строгий
                _STRICT[0] = строгий.Strict()
            cands = [keep] + [(keep[0], s, keep[2]) for s in KEEP_SEEDS if s != keep[1]]
            # DUB_KEEP_KINDS=громкая,персонаж — ещё образцы этого же персонажа (тембр всё равно сверяется с нынешним)
            for k2 in filter(None, os.environ.get('DUB_KEEP_KINDS', '').split(',')):
                cands += [(k2, s, 0) for s in (42, 7, 123, 2024)]
            cur = os.path.join(KEEP_FROM, kit.v, key + '.ogg')
            if os.environ.get('DUB_KEEP_CUR'):      # на место: нынешний файл убран, его копия — в Корзине
                cur = os.path.join(os.environ['DUB_KEEP_CUR'], kit.v, key + '.до-правки.ogg')
            cur_xv = _STRICT[0].xvec([P.load16(cur)])[0] if os.path.exists(cur) else None
            if KEEP_GOAL == 'высота' and e:     # высота и мелодия ближе к оригиналу (обычный для голоса сдвиг)
                import интонация as I
                oi = _STRICT[0].orig_info(P.load16(orig))
                c_orig = I.contour_file(orig)
    question = ('?' in text or STRICT) and bool(e) and bool(cands) and not keep
    qs = []
    if not keep:
        c_orig = None
    if question:
        import интонация as I
        c_orig = I.contour_file(orig)
        k0 = cands[0][0]
        seeds = st and __import__('строгий').EXTRA_SEEDS or (5, 77, 9, 300, 11, 555)
        cands += [(k0, s, 0) for s in seeds if (k0, s, 0) not in cands]
        question = c_orig is not None

    best, notes, extra = None, [], False
    no_eng = [False, False]     # [есть дубль по реплике без английского, уже добавили запасные образцы]
    for n, (kind, seed, margin) in enumerate(cands):
        if kind == 'реплика':
            ref, rt = orig, en_text
        elif kind == 'громкая':
            c = kit.loud(f_orig)
            if not c:
                continue
            ref, rt = c[0], c[1]
        elif kind == 'склейка':
            if game > 7 or not kit.calm:
                continue
            ref = os.path.join(TMP, 'glued.wav')
            glue(kit.calm[0], orig, ref)
            rt = kit.calm[1] + ' ' + en_text
        elif kind == 'спокойная':    # строгий запасной: другая фраза этого голоса, без английского этой реплики
            if not kit.calm:
                continue
            ref, rt = kit.calm
        elif kind == 'донор':
            ref, rt = donor
        else:
            ref, rt = persona
        before = set(U._ref_audio_cache)
        ref_file, ref_text = preprocess_ref_audio_text(ref, rt, show_info=quiet)
        ref_len = sf.info(ref_file).duration
        fixed = ''
        for mult in MULTS:
            kw = {}
            if game:
                kw['fix_duration'] = ref_len + (target_seconds(game, stressed) + margin) * mult
            with contextlib.redirect_stdout(io.StringIO()):     # F5 печатает каждый текст
                raw, sr, spec = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=stressed,
                                          seed=seed, show_info=quiet, progress=None, **kw)
            raw = np.asarray(raw, dtype='float32')
            if S.no_room(raw, sr):      # не договорил — дописываем только конец
                for add in (0.4, 0.7):
                    r2 = S.extend_end(tts, ref_file, ref_text, stressed, raw, sr, spec, seed, add=add)
                    if r2 is None:
                        break
                    raw, spec = np.asarray(r2[0], dtype='float32'), r2[1]
                    if not S.no_room(raw, sr):
                        fixed = ' дописан конец'
                        break
            out = S.no_room(raw, sr) or S.ran_out(raw, sr)
            if not out or not game:
                break
        if kind in ('реплика', 'склейка'):
            # образец только этой фразы — и наш файл, и второй, который tts.infer делает из него ещё раз;
            # голос персонажа, донор и громкий образец общие, их держим в кэше
            _TEMP_REFS.update(v for k, v in U._ref_audio_cache.items() if k not in before)
        wav = S.trim(raw, sr)
        p16 = os.path.join(TMP, 'cand.wav')
        sf.write(p16, wav, sr)
        w16, tail = P.load16(p16, True)
        heard = asr([w16])[0].strip()
        bad = P.verdict(text, heard, tail)
        if not bad:
            # английский хвост образца в начале («Please, подожди» — Anatoly 02.12.2026): Whisper с
            # language='ru' его «переводит», поэтому начало слушаем ещё раз без подсказки языка
            import проверка_англ as E
            import язык_начала as LN
            h1 = E.first_half_text(asr, [w16])[0]
            if E.is_english(h1) and LN.translit_sim(h1, text) < 0.7:
                bad = 'начало'
        f = S.f0(wav, sr)
        hi = S.too_high(f, f_orig, 0 if own else kit.f_spk)
        sp = S.split(wav, sr)
        two = sp > S.SPLIT_MAX
        # тишина: у коротких реплик был один дубль, и F5 иногда выдавал пустой звук — 88 файлов
        # («Привет», «Ладно»; проверка 02.12.2026). Whisper на тишине «слышит» что угодно, поэтому меряем звук.
        silent = not len(wav) or float(np.abs(wav).max()) < SILENT_PEAK
        score = hi + (1.0 if bad else 0) + (0.5 if out else 0) + (1.0 if two else 0) + (5.0 if silent else 0)
        sim, s_why = None, ''
        if st and not silent:
            pen, s_why, sim = st.judge(asr, kit.v, text, w16, oi)
            score += pen
        if silent and not extra:     # ещё дубли тем же образцом: другие seed и больше времени
            extra = True
            cands += [(kind, 7, MARGIN), (kind, 2024, MARGIN), (kind, 123, 2 * MARGIN), (kind, 777, 3 * MARGIN)]
        if kind == 'персонаж' and use_line and not keep:     # в «том же голосе» сверка тембра вместо штрафа
            score += PERSONA_PENALTY
        # строгий: все дубли по реплике с английским началом (солдат «На днях я нажрался…», проба 12.12.2026:
        # 16 из 16) — ещё дубли по общему образцу голоса и склейке, где английского текста нет
        eng = bool(bad == 'начало' or 'англ' in s_why)
        if st and kind in ('реплика', 'склейка') and not eng:
            no_eng[0] = True
        if st and n == len(cands) - 1 and not no_eng[0] and not no_eng[1]:
            no_eng[1] = True
            cands += [('спокойная', s, 0) for s in (42, 7, 123, 2024, 777, 5)]
            cands += [('персонаж', s, 0) for s in (7, 123, 2024)]
        notes.append('%s/%d%s %.0fГц%s%s%s%s%s' % (
            kind, seed, '+запас' if margin else '', f, ' высоко' if hi else '', ' два голоса' if two else '',
            ' ×%.2f' % mult if mult > 1 else '', fixed, (' ' + bad) if bad else '') + (' тишина' if silent else '')
            + ((' ' + s_why) if s_why else ''))
        if keep:
            xs = _STRICT[0]
            sc = float((xs.xvec([w16])[0] * cur_xv).sum()) if cur_xv is not None else 1.0
            dn = (xs.dnsmos.score_wave(w16, 16000) or {}).get('sig', 0)
            notes[-1] += ' к нынешнему %.2f DNSMOS %.2f' % (sc, dn)
            if os.environ.get('DUB_KEEP_ALL'):      # проба: каждый дубль отдельным файлом
                sf.write(os.path.join(DONE, kit.v, '%s.%s-%d.ogg' % (key, kind, seed)), wav, sr,
                         format='OGG', subtype='VORBIS')
            # английское начало — тем же замером, что большая проверка (вероятность языка по первым 1,5 с):
            # прежняя проверка «≥6 латинских букв» пропускала 251 реплику (12.12.2026)
            import большая_проверка as BP
            pe = xs.p_en(asr, w16)
            w1 = re.findall(r'[а-яё]+(?:-[а-яё]+)?', text.lower())
            if pe > 0.5 and not (w1 and w1[0] in BP._EN_OK):
                score += 1.0
                notes[-1] += ' англ %.2f' % pe
            metric = dn if KEEP_GOAL == 'металл' else sc
            if KEEP_GOAL == 'высота' and oi and oi['f0']:
                import math
                import большая_проверка as BP
                f0t, _ = BP._f0(w16)
                pr = xs.norm.get(kit.v, {}).get('pr') or 0.0
                mel = I.similarity(I.contour(wav, sr), c_orig) if c_orig is not None else 0.0
                metric = (-abs(math.log2(f0t / oi['f0']) - pr) if f0t else -9) + 0.5 * mel
                notes[-1] += ' высота %.0f мелодия %.2f' % (f0t or 0, mel)
            if score == 0 and sc >= KEEP_SIM:
                takes.append((metric, wav, sr, len(notes) - 1))
                if KEEP_GOAL == 'текст':    # новый текст: первый чистый дубль — нынешние образец и seed
                    break
        if best is None or score < best[0]:
            best = (score, wav, sr, len(notes) - 1)    # номер в notes, не в cands: часть дублей пропускается
        if keep:
            continue    # все seed, выбор после цикла
        if question and score == 0:
            mel = I.similarity(I.contour(wav, sr), c_orig)
            # строгий: мелодия + тембр ближе к оригиналу (Anatoly: «приблизить интонацию к оригиналу», 12.12.2026)
            qs.append((mel + (sim or 0), wav, sr, len(notes) - 1))
            notes[-1] += ' мелодия %.2f' % mel + (' тембр %.2f' % sim if sim is not None else '')
            if len(qs) >= (__import__('строгий').TAKES if st else Q_TAKES):
                break
            continue
        if score == 0:
            break
    if qs:
        q = max(qs, key=lambda x: x[0])
        best = (0, q[1], q[2], q[3])
    if takes:
        q = max(takes, key=lambda x: x[0])
        best = (0, q[1], q[2], q[3])
    elif keep:
        notes.append('ни один дубль не близок к нынешнему по тембру')
    notes[best[3]] = '→' + notes[best[3]]
    out_wav, g_note = best[1], ''
    if st:
        p16 = os.path.join(TMP, 'cand.wav')
        sf.write(p16, out_wav, best[2])
        out_wav, g_note = st.gain(kit.v, out_wav, P.load16(p16), oi)
    return out_wav, best[2], 'оригинал %.0fГц обычно %.0fГц%s%s%s; %s' % (
        f_orig, kit.f_spk, ' крик' if shout else '', ref_note, g_note, '; '.join(notes))


def main():
    os.makedirs(DONE, exist_ok=True)
    if os.path.exists(STOP):
        os.remove(STOP)
    try:
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)   # компьютер не тормозит
    except Exception:
        pass
    title('Дубляж — подготовка')
    log('=== старт')
    drop_old_temp()
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'),
                                      delimiter='\t') if r['голос']]
    all_of_voice = {}
    for r in rows:
        all_of_voice.setdefault(r['голос'], []).append(r)
    if ONLY:
        rows = [r for r in rows if r['ключ'] in ONLY]
    if VOICES_ONLY:
        rows = [r for r in rows if r['голос'] in VOICES_ONLY]
    if FEMALE_DONOR:
        import подбор as S
        S.too_high = lambda *a: 0.0     # женский голос у мужского героя «выше оригинала» — так и задумано
    by_voice = {}
    for r in rows:
        by_voice.setdefault(r['голос'], []).append(r)
    order = sorted(by_voice, key=lambda v: -len(by_voice[v]))    # сначала самые говорливые
    total = len(rows)

    def out_path(r):
        return os.path.join(DONE, r['голос'], r['ключ'] + '.ogg')

    done = sum(os.path.exists(out_path(r)) for r in rows)
    log('реплик %d, готово %d, осталось %d' % (total, done, total - done))
    if done >= total:
        log('всё уже готово'); return

    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    en = load_lines(A.EN)
    if A.DLC:
        # общие реплики DLC (aidialogstringinfo_*…) — английский текст только в основной игре;
        # без него нет образца «по реплике» (54, 27.11.2026)
        en = dict(load_lines('0020'), **en)
    overrides = load_overrides()
    female = female_voices()
    from ruaccent import RUAccent
    import проверка as P
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    fix_onnx_inputs(acc)
    model = Model()
    asr = [None]        # распознавание речи — для подбора дубля; выгружается вместе с F5
    session_n, session_t = 0, time.time()
    since_check = GAME_CHECK_EVERY
    errors_in_row = 0
    base_mem = None

    for v in order:
        todo = [r for r in by_voice[v] if not os.path.exists(out_path(r))]
        if not todo:
            continue
        _slow[0] = SLOW_VOICES.get(v, SLOW_LETTERS_PER_SEC)
        ref_dir = os.path.join(REFS, v)
        if not os.path.exists(os.path.join(ref_dir, 'ref.wav')):
            kind = build_ref(v, ref_dir, en, all_of_voice[v], by_stem)
            if not kind:
                log('%s: не из чего собрать образец, пропускаю %d реплик' % (v, len(todo)))
                continue
            log('%s: образец %s' % (v, kind))
        persona = (os.path.join(ref_dir, 'ref.wav'),
                   open(os.path.join(ref_dir, 'ref.txt'), encoding='utf-8').read().strip())
        kit = Kit(v, all_of_voice[v], en, by_stem)

        os.makedirs(os.path.join(DONE, v), exist_ok=True)

        for r in todo:
            if os.path.exists(STOP):
                os.remove(STOP)
                log('=== остановлено ярлыком «стоп», готово %d из %d' % (done, total))
                return
            since_check += 1
            if since_check >= GAME_CHECK_EVERY:
                since_check = 0
                if game_running():
                    model.free()
                    asr[0] = None
                    torch.cuda.empty_cache()
                    log('запущена игра — пауза')
                    title('Дубляж — пауза: запущена игра')
                    while game_running():
                        # «Стоп» на шкале у «вопросов» кладёт свой файл СТОП-вопросы; во время паузы
                        # задача его в СТОП не переносит (нет вывода) — смотрим оба (07.12.2026)
                        if os.path.exists(STOP) or os.path.exists(STOP + '-вопросы'):
                            if os.path.exists(STOP): os.remove(STOP)
                            log('=== остановлено во время паузы'); return
                        time.sleep(15)
                    log('игра закрыта — продолжаю')
                    session_n, session_t = 0, time.time()
            text = ru_text(r, female | ({r['голос']} if FEMALE_DONOR else set()))
            if not any(c.isalpha() for c in text):
                continue
            t_item = time.time()
            e = by_stem.get((v + '_' + r['ключ']).lower())
            try:
                stressed = fix_vse(text, acc.process_all(text), en[r['ключ']][1] if r['ключ'] in en else '')
                tts = model.load()
                if asr[0] is None:
                    asr[0] = P.Asr()
                # реплика важнее голоса, пакет («dlc:» / «игра:») важнее общего: один номер голоса
                # в игре и DLC бывает разными людьми (nhm_adult_citizen_4: в игре мужчина, в DLC — нет)
                pk = 'dlc' if A.DLC else 'игра'
                spec = FEMALE_DONOR or next((overrides[x] for x in (pk + ':' + v + '/' + r['ключ'], v + '/' + r['ключ'], pk + ':' + v, v)
                                             if x in overrides), None)
                high = bool(spec and spec.startswith('высокие:'))
                if high:
                    spec = spec[len('высокие:'):]
                donor = (spec if spec == 'реплика' else donor_ref(spec, en, by_stem, kit)) if spec else None
                wav, sr, why = dub_line(tts, asr[0], kit, persona, e, r['ключ'], en, text, stressed, donor, high)
                dst = out_path(r)
                sf.write(dst + '.part', wav, sr, format='OGG', subtype='VORBIS')
                os.replace(dst + '.part', dst)
                with open(PICK_LOG, 'a', encoding='utf-8') as f:
                    f.write('%s\t%s\t%s\n' % (v, r['ключ'], why))
                if DUB_LOAD < 1:    # доля времени работы видеокарты (20.11.2026)
                    time.sleep((time.time() - t_item) * (1 / DUB_LOAD - 1))
            except torch.cuda.OutOfMemoryError:
                model.free()
                log('не хватило видеопамяти на %s — повторю позже' % r['ключ'])
                time.sleep(30)
                continue
            except Exception:
                log('ошибка на %s/%s:\n%s' % (v, r['ключ'], traceback.format_exc()))
                errors_in_row += 1
                if errors_in_row >= 5:
                    # подряд ошибки — обычно кончилась память; не сыпать ими, а начать заново
                    log('5 ошибок подряд — перезапуск')
                    sys.exit(RESTART_CODE)
                continue
            errors_in_row = 0
            done += 1; session_n += 1
            if LIMIT and session_n >= LIMIT:
                log('=== проба: сделано %d реплик, %.1f с на реплику' %
                    (session_n, (time.time() - session_t) / session_n))
                return
            speed = (time.time() - session_t) / session_n
            left_h = (total - done) * speed / 3600
            pct = 100.0 * done / total
            title('Дубляж %.1f%% — %d из %d, осталось ~%.0f ч' % (pct, done, total, left_h))
            mem = private_gb()
            if base_mem is None:
                base_mem = mem      # после загрузки моделей ~7 ГБ — это норма
            if mem > base_mem + MEM_GROWTH_GB:
                # память процесса растёт (18.11.2026 дорос до 18 ГБ и уронил систему) —
                # выходим с кодом 3, дубляж-старт.ps1 запустит заново с чистой памятью
                log('память процесса %.1f ГБ — перезапуск' % mem)
                sys.exit(RESTART_CODE)
            if session_n % 25 == 1:
                print('%5.1f%%  %4.1f ГБ  %-24s %s' % (pct, mem, v, text[:60]), flush=True)
                with open(PROGRESS, 'w', encoding='utf-8') as f:
                    # осталось — в репликах и минутах (часы с округлением давали «0 ч», 20.11.2026)
                    f.write('Готово %d из %d реплик (%.1f%%)\nОсталось %d реплик, примерно %.0f мин\n'
                            'Сейчас: %s\nОбновлено: %s\n' % (done, total, pct, total - done, left_h * 60, v,
                                                              time.strftime('%d.%m.%Y %H:%M')))
    log('=== всё готово: %d из %d' % (done, total))


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        log('=== прервано')
