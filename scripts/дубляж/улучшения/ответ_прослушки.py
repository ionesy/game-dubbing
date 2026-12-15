r"""Ответ Anatoly на прослушки «Женские голоса», «Короткие высокие», «Machine Mantis» (03.12.2026).
--поставить  — Mantis: вариант А; «Но, пошла!» (Ludvig) — оригинальный звук («-» в текст-правки.tsv);
               нищенка nhw_child_beggar_2 — детский голос из 36 (голоса-правки.tsv); ручные отметки для выбранных
               вариантов ударений.
--убрать     — .ogg реплик «темп*» (теперь звучит «тэмп») и всех реплик nhw_child_beggar_2 → Корзина, ключи для генератора.
--лучшие     — Марселла (DLC, «металл» по DNSMOS) и Oongka «Понятно.» (съеден конец): лучший чистый дубль.
--прослушка  — Примеры\Прослушка 03.12\Ответ — правки: было / стало / оригинал."""
import filecmp
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

BIN = os.path.join(O.BIN, 'ответ-0312')
KEYS = os.path.join(O.BIN, 'ответ-0312-ключи.txt')
LIST = os.path.join(O.DONE, 'ответ-0312.tsv')      # пакет, голос, ключ, что
LISTEN = os.path.join(O.OUT_ROOT, 'Прослушка 03.12')
CHILD = 'реплика:nhw_child_citizen_2/aidialogstringinfo_affinity_low_52037'
BEGGAR = 'nhw_child_beggar_2'
TEMP = re.compile(r'(?i)(?<![а-яё])темп(|а|е|у|ом|ы|ов|ам|ами|ах)(?![а-яё])')


def log(pack, v, k, what):
    with open(LIST, 'a', encoding='utf-8') as f:
        f.write('\t'.join((pack, v, k, what)) + '\n')


def move_out(v, k):
    p = O.ogg_path(v, k)
    if os.path.exists(p):
        os.makedirs(os.path.join(BIN, v), exist_ok=True)
        os.replace(p, os.path.join(BIN, v, k + '.ogg'))
        return True
    return False


def put():
    import ударения_правки as U
    man = O.manual_set()
    # Mantis — вариант А
    v, k = 'unique_machinemantis', 'quest_orcneutralzone_closedialog_00001'
    a = [f for f in os.listdir(os.path.join(LISTEN, 'Machine Mantis')) if 'вариант А' in f][0]
    os.makedirs(os.path.dirname(O.ogg_path(v, k)), exist_ok=True)
    shutil.copy(os.path.join(LISTEN, 'Machine Mantis', a), O.ogg_path(v, k))
    O.note_manual(k, v, 'Anatoly 03.12: Mantis — вариант А')
    log('игра', v, k, 'Mantis — вариант А')
    # Ludvig «Но, пошла!» — оригинал
    v, k = 'unique_ludvig', 'silver_armor_boss_0010_dlc_npc_00_00041'
    with open(os.path.join(O.DUB, 'текст-правки.tsv'), 'a', encoding='utf-8') as f:
        f.write('%s\t%s\t-\tAnatoly 03.12.2026: оставить оригинал (короткие высокие 12)\n' % (k, v))
    move_out(v, k)
    log('игра', v, k, 'оригинал (без нашего звука)')
    # нищенка — детский голос
    with open(os.path.join(O.DUB, 'голоса-правки.tsv'), 'a', encoding='utf-8') as f:
        f.write('%s\t%s\t03.12.2026: синтовый голос — детский из 36 (Anatoly, короткие высокие 14)\n' % (BEGGAR, CHILD))
    # ручные отметки для выбранных вариантов ударений — чтобы следующие проходы их не трогали
    for k, v, _ in U.VARS:
        if (v, k) not in man:
            O.note_manual(k, v, 'Anatoly 03.12: ударение — выбранный вариант')
    O.say('поставлено: Mantis А, Ludvig — оригинал, нищенка — детский голос, ручные отметки %d' % len(U.VARS))


def take_out():
    import генератор as G
    keys, n = set(), 0
    for pack, r in O.rows_all():
        v, k = r['голос'], r['ключ']
        why = 'тэмп' if TEMP.search(G.src_text(r)) else ('детский голос' if v == BEGGAR else '')
        if why and move_out(v, k):
            keys.add(k)
            n += 1
            log(pack, v, k, why)
    with open(KEYS, 'w', encoding='utf-8') as f:
        f.write(','.join(sorted(keys)))
    O.say('убрано: %d' % n)


def best(forced=None):
    """forced — [(голос, ключ, почему)]: заменить на лучший чистый дубль без сравнения с текущим
    (крик Марселлы 06 — у оригинала sig < 2,5, фильтр её пропускал; «Понятно.» — беда в конце, не в металле)."""
    import генератор as G
    sys.path.insert(0, os.path.join(O.ROOT, 'инструменты', 'dnsmos'))
    import dnsmos as M
    from сопоставить import load_lines
    from образец_f5 import clean_en
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    tmp = tempfile.mkdtemp(prefix='cd_otvet_')
    rows = {(r['голос'], r['ключ']): (pack, r) for pack, r in O.rows_all()}
    jobs = []
    # Oongka «Понятно.» из «Короткие высокие» 15 — какой ключ, узнаём по файлу
    d = os.path.join(LISTEN, 'Короткие высокие')
    f15 = [f for f in os.listdir(d) if f.startswith('15 ') and f.endswith('наш.ogg')][0]
    for (v, k), (pack, r) in rows.items():
        p = O.ogg_path(v, k)
        if v == 'unique_oongka' and os.path.exists(p) and filecmp.cmp(p, os.path.join(d, f15), shallow=False):
            jobs.append((pack, v, k, 'съеден конец'))
    # Марселла — DLC, sig < 2.9 при чистом оригинале
    for (v, k), (pack, r) in rows.items():
        p = O.ogg_path(v, k)
        if v == 'unique_marcella' and os.path.exists(p):
            s = M.score(p)['sig']
            if s < 2.9:
                o = O.decode(O.wem_path(pack, v, k), os.path.join(tmp, 'o.wav'))
                if M.score(o)['sig'] >= 2.5:
                    jobs.append((pack, v, k, 'металл %.2f' % s))
    if forced:
        jobs = [(rows[(v, k)][0], v, k, why) for v, k, why in forced]
    O.say('лучшие: %d — %s' % (len(jobs), ', '.join(j[2] for j in jobs)))
    gen = O.Gen()
    for pack, v, k, why in jobs:
        O.wait_game(G)
        r = rows[(v, k)][1]
        o = O.decode(O.wem_path(pack, v, k), os.path.join(tmp, '%s.wav' % k))
        ow, osr = O.load(o)
        text = gen.text(r)
        sec = G.target_seconds(len(ow) / osr, gen.stressed(text))
        cur = M.score(O.ogg_path(v, k))['sig']
        top = None
        for cfg, seed in [(2.0, 7), (2.0, 42), (3.0, 7), (3.0, 42), (2.0, 2024), (3.0, 2024), (2.0, 123), (3.0, 123)]:
            for mul in (1.0, 1.15):
                for wav, sr, c, s in gen.takes(o, clean_en(en[k][1]) if k in en else '', text, sec * mul, [(cfg, seed)]):
                    if gen.heard_ok(text, wav, sr):
                        continue
                    sig = M.score_wave(wav, sr)['sig']
                    if top is None or sig > top[0]:
                        top = (sig, wav, sr)
            if top and top[0] >= 3.3:
                break
        if top and (forced or top[0] >= 2.9 or top[0] > cur + 0.3):
            os.makedirs(os.path.join(BIN, v), exist_ok=True)
            if not os.path.exists(os.path.join(BIN, v, k + '.ogg')):
                shutil.copy(O.ogg_path(v, k), os.path.join(BIN, v, k + '.ogg'))
            O.write_ogg(v, k, top[1], top[2])
            O.note_manual(k, v, 'Anatoly 03.12: %s → лучший дубль sig %.2f' % (why, top[0]))
            log(pack, v, k, '%s → sig %.2f' % (why, top[0]))
            O.say('%s %s: %s → sig %.2f' % (v, k, why, top[0]))
        else:
            O.say('%s %s: %s — лучше не вышло (%s)' % (v, k, why, '%.2f' % top[0] if top else 'нет чистого'))
    shutil.rmtree(tmp, ignore_errors=True)


def variants53(n=4):
    """Голос 53 (nhw_adult_citizen_4, DLC) — крик «Да здравствует Деменисс!», интонация слабая.
    Образец — оригинал самой реплики; много дублей, чистые (распознавание + без металла), из них —
    самые живые (ближе к оригиналу по размаху тона и громкости) → Примеры\\Прослушка 03.12\\Голос 53."""
    import генератор as G
    sys.path.insert(0, os.path.join(O.ROOT, 'инструменты', 'dnsmos'))
    import dnsmos as M
    from сопоставить import load_lines
    from образец_f5 import clean_en
    import soundfile as sf
    v, k, pack = 'nhw_adult_citizen_4', 'damianstory_1600_dlc_extra_00411', 'dlc'
    en = dict(load_lines('0020'), **load_lines('dlc/dlc_01/0020'))
    r = {(x['голос'], x['ключ']): x for p, x in O.rows_all()}[(v, k)]
    out = os.path.join(LISTEN, 'Голос 53')
    os.makedirs(out, exist_ok=True)
    o = O.decode(O.wem_path(pack, v, k), os.path.join(out, 'оригинал.wav'))
    shutil.copy(O.ogg_path(v, k), os.path.join(out, 'сейчас.ogg'))
    ow, osr = O.load(o)
    o_live = O.lively(ow, osr)
    o_sig = M.score_wave(ow, osr)['sig']
    gen = O.Gen()
    # в звуке толпа кричит только «Long live Demeniss!» (3,6 с), субтитр длиннее — с субтитром образца
    # F5 продолжал английскую речь («начало» в 19 из 20). Образцу — текст по звуку.
    ref_text = 'Long live Demeniss!'
    cur_w, cur_sr = O.load(O.ogg_path(v, k))
    O.say('53: оригинал sig %.2f, живость сейчас %.2f' % (o_sig, O.live_dist(O.lively(cur_w, cur_sr), o_live)))
    lst = []
    for tag, text, letters in (('полная', gen.text(r), 'АБ'), ('как в звуке', 'Да здравствует Деменисс!', 'ВГ')):
        good, why = variants53_takes(gen, G, M, o, ow, osr, o_live, ref_text, text)
        for letter, (dist, sig, wav, sr, c, s) in zip(letters, good):
            sf.write(os.path.join(out, 'вариант %s — %s.ogg' % (letter, tag)), wav, sr, format='OGG', subtype='VORBIS')
            lst.append('%s  %s: %s — живость %.2f (меньше — ближе к оригиналу), sig %.2f, cfg %.0f seed %d'
                       % (letter, tag, text, dist, sig, c, s))
        O.say('53 %s: чистых %d; %s' % (tag, len(good), why))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        'В оригинале толпа кричит только «Long live Demeniss!», субтитр длиннее («A new age, a new Demeniss! …»).\n'
        'А, Б — полная фраза субтитра; В, Г — только то, что звучит. «сейчас» — что стоит.\n\n' + '\n'.join(lst) + '\n')


def variants53_takes(gen, G, M, o, ow, osr, o_live, ref_text, text):
    sec = G.target_seconds(len(ow) / osr, gen.stressed(text))
    good, why = [], {}
    for cfg in (2.0, 3.0):
        for seed in (7, 42, 2024, 123, 5, 77, 9, 300):
            O.wait_game(G)
            for wav, sr, c, s in gen.takes(o, ref_text, text, sec * 1.1, [(cfg, seed)]):
                # распознавание пишет «Деменис»/«Демениз» и бракует крик по тексту — сверяем с одной «с»
                bad = gen.heard_ok(text.replace('Деменисс', 'Деменис'), wav, sr)
                sig = M.score_wave(wav, sr)['sig']
                why[bad or ('металл' if sig < 2.4 else 'чисто')] = why.get(bad or ('металл' if sig < 2.4 else 'чисто'), 0) + 1
                if bad or sig < 2.4:      # у оригинала самого sig 2,84 (крик толпы) — оценка ненадёжна, порог ниже обычного
                    continue
                good.append((O.live_dist(O.lively(wav, sr), o_live), sig, wav, sr, c, s))
    good.sort(key=lambda x: x[0])
    return good, why


def listen():
    import random
    import генератор as G
    out = os.path.join(LISTEN, 'Ответ — правки')
    os.makedirs(out, exist_ok=True)
    recs = [ln.rstrip('\n').split('\t') for ln in open(LIST, encoding='utf-8') if ln.strip()]
    rows = {(r['голос'], r['ключ']): r for pack, r in O.rows_all()}
    random.seed(5)
    beg = [x for x in recs if x[3] == 'детский голос']
    temp = [x for x in recs if x[3] == 'тэмп']
    bari = [x for x in temp if x[1] == 'unique_witch_bari']
    pick = ([x for x in recs if x[3].startswith(('Mantis', 'металл', 'съеден'))]
            + random.sample(beg, min(5, len(beg))) + bari + random.sample([x for x in temp if x not in bari], 2))
    lst, i = [], 0
    for pack, v, k, what in pick:
        if not os.path.exists(O.ogg_path(v, k)):
            continue
        i += 1
        txt = G.clean_ru(rows[(v, k)]['текст'])
        base = '%02d %s — %s' % (i, what.split(' →')[0], O.safe(txt, 34))
        O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
        shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
        old = os.path.join(BIN, v, k + '.ogg')
        if os.path.exists(old):
            shutil.copy(old, os.path.join(out, base + ' — было.ogg'))
        lst.append('%02d  %-28s %s: %s' % (i, what, v, txt))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        'Послушай «стало». Рядом «было» (что стояло) и английский оригинал.\n\n' + '\n'.join(lst) + '\n')
    miss = [r for r in recs if r[3] in ('тэмп', 'детский голос') and not os.path.exists(O.ogg_path(r[1], r[2]))]
    O.say('прослушка: %d; без звука: %d' % (i, len(miss)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1] if len(sys.argv) > 1 else ''
    if a == '--принудительно':     # голос/ключ/почему ...
        best([tuple(x.split('/', 2)) for x in sys.argv[2:]])
        sys.exit()
    {'--поставить': put, '--убрать': take_out, '--лучшие': best, '--прослушка': listen, '--53': variants53}[a]()
