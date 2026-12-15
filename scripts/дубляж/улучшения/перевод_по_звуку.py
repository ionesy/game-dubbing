"""Шаг 6 (03.12.2026): свой перевод там, где актёр говорит не то, что в субтитре.
Берёт звук-субтитры.tsv (сходство < 0,6), группирует по услышанному тексту, переводы — словарь ниже
(переведено вручную по звуку; ошибки Whisper, вымышленный язык, хоры и акценты — не трогаем).
'?' — короткий звук: решает длина оригинала (стон → '-', слово → короткий перевод из SHORT).
Дописывает в текст-правки.tsv (почему = «перевод по звуку: <англ>») и печатает ключи для переозвучки.
  --проба  только показать, ничего не писать."""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

FICT = ('unique_titan', 'unique_darkness_king', 'unique_antumbra', 'unique_ancient')
FIX = os.path.join(O.DUB, 'текст-правки.tsv')
KEYS = os.path.join(O.DONE, 'перевод-по-звуку-ключи.txt')

# услышанный текст (как у Whisper) → русский
T = {
    "Yes, I suppose that's possible.": "Да, полагаю, такое возможно.",
    "Well, that's certainly one perspective.": "Что ж, это, конечно, тоже точка зрения.",
    "The gold leaves will come for you.": "Золотой Лист до тебя доберётся.",
    "What's he got to do with you anyway?": "Да тебе-то какое до него дело?",
    "There's no need for all this! Just let me go!": "Не нужно всего этого! Просто отпусти меня!",
    "Let go of me, idiots!": "Отпустите меня, идиоты!",
    "You think I've committed some great crime?": "Думаешь, я совершил какое-то страшное преступление?",
    "This is madness.": "Это безумие.",
    "You dare defy righteousness?": "Ты смеешь идти против праведности?",
    "You foul creature!": "Мерзкая тварь!",
    "Look at you scurrying around like a rat!": "Ишь, мечешься, как крыса!",
    "Fuck! That did hurt a little.": "Чёрт! А ведь немного больно.",
    "Wait, wait, wait! What is it you want to know?": "Стой, стой, стой! Что ты хочешь знать?",
    "The darkness will take your body and soul!": "Тьма заберёт твоё тело и душу!",
    "What do you want from me?": "Чего ты от меня хочешь?",
    "I've committed no crime!": "Я не совершал никакого преступления!",
    "Keep this up and you'll regret it.": "Продолжишь — пожалеешь.",
    "Is the truth too much for you?": "Правда для тебя слишком тяжела?",
    "For the glory of Bastyr!": "Во славу Бастье!",
    "All in service to the righteous cause!": "Всё ради праведного дела!",
    "Oh, you're still no match for me!": "Ох, ты мне всё ещё не ровня!",
    "I'll give you what I can. Just let me go.": "Дам тебе, что смогу. Только отпусти.",
    "Not bad, eh?": "Неплохо, а?",
    "Let go! Or I'll cut you down as well.": "Отпусти! Не то и тебя зарублю.",
    "This is all a waste of your time.": "Ты зря тратишь время.",
    "Who are you to treat me this way?": "Кто ты такой, чтобы так со мной обращаться?",
    "Slaves? They wanted to do it themselves!": "Рабы? Да они сами этого хотели!",
    "Let go of me!": "Отпусти меня!",
    "Just, just let me live.": "Просто... просто дай мне жить.",
    "I'm telling the truth! I'm poor as dirt!": "Я правду говорю! Я нищий, как церковная мышь!",
    "Do you even know who you're dealing with?": "Ты хоть знаешь, с кем связался?",
    "You damn lunatic!": "Чёртов псих!",
    "You think this will make me talk?": "Думаешь, так я заговорю?",
    "Stop! Stop hitting me!": "Хватит! Хватит меня бить!",
    "You're begging me to kill you!": "Сам напрашиваешься, чтобы я тебя убил!",
    "I'll cut you down!": "Я тебя зарублю!",
    "I'll snuff out your breath.": "Я из тебя дух вышибу.",
    "There's other people making even more of a fuss.": "Другие вон шумят ещё больше.",
    "Want me to skin you too?": "Хочешь, и с тебя шкуру спущу?",
    "Let me go and we'll talk it over.": "Отпусти, и мы всё обсудим.",
    "Wait, wait, listen to me.": "Стой, стой, послушай меня.",
    "Tell me plain, what crime am I being accused of?": "Скажи прямо, в чём меня обвиняют?",
    "Can't hold out much longer.": "Долго я так не протяну.",
    "I'll hunt you down and end you.": "Я выслежу тебя и прикончу.",
    "You'll rot by the road when I'm done!": "Сгниёшь у дороги, когда я с тобой закончу!",
    "Untie me, or I'll make your life a misery.": "Развяжи меня, или я превращу твою жизнь в ад.",
    "You think I've never slain a human?": "Думаешь, я никогда не убивал людей?",
    "A little lamb walking into the slaughterhouse.": "Ягнёнок сам идёт на бойню.",
    "Here's the coin you're after! Pathetic!": "Вот твои монеты! Жалкое зрелище!",
    "I'll carve you up till you beg.": "Я буду резать тебя, пока не взмолишься.",
    "I bit my tongue.": "Ай... язык прикусил...",
    "Let's talk about it over a drink.": "Давай обсудим это за выпивкой.",
    "So let's pretend none of this happened and have a serious talk.": "Давай сделаем вид, что ничего не было, и поговорим серьёзно.",
    "You fucking rat!": "Ах ты, крыса поганая!",
    "We can talk this through!": "Мы можем всё обсудить!",
    "I shall teach you a lesson, you fool!": "Я преподам тебе урок, глупец!",
    "You're mine to kill!": "Ты умрёшь от моей руки!",
    "The world! I can see it growing darker!": "Мир! Я вижу, как он темнеет!",
    "Ah! Darkness is coming for me!": "А! Тьма идёт за мной!",
    "Open your eyes! See the truth!": "Открой глаза! Узри истину!",
    "Darkness will come for you!": "Тьма придёт за тобой!",
    "Darkness, take me!": "Тьма, забери меня!",
    "Struggle all you like! It won't save you!": "Трепыхайся сколько хочешь! Это тебя не спасёт!",
    "That's it! That's all you've got!": "И всё? Это всё, что ты можешь?",
    "The prey walks right into my clutches!": "Добыча сама идёт мне в руки!",
    "My axe never misses its mark.": "Мой топор не знает промаха.",
    "If you've got the guts, step right in!": "Если смелости хватит — подходи!",
    "Now it's a race!": "Вот теперь это гонка!",
    "You haven't won yet.": "Ты ещё не победил.",
    "I'll have you eating my dust soon enough!": "Скоро будешь глотать мою пыль!",
    "You think that's impressive?": "Думаешь, это впечатляет?",
    "What a little rain!": "Подумаешь, дождик!",
    "I'm soaked!": "Я промок до нитки!",
    "I look so nice today too!": "А я сегодня так хорошо выгляжу!",
    "Ugh, I should head inside.": "Ух, пойду-ка я под крышу.",
    "How refreshing!": "Как освежает!",
    "You're nothing but pray to me.": "Ты для меня просто добыча.",
    "I'll claim your hide as my trophy.": "Твоя шкура станет моим трофеем.",
    "There's nothing more I can say!": "Мне больше нечего сказать!",
    "I'm telling you, stop!": "Говорю тебе, хватит!",
    "Here's to us! Still standing and breathing.": "За нас! Всё ещё живы и на ногах!",
    "Lux with me today!": "Сегодня удача со мной!",
    "You always say that!": "Ты всегда так говоришь!",
    "If the road ahead is long, you'll want a good wagon.": "Если путь долгий, нужна хорошая повозка.",
    "Our wagons can handle rough weather with ease.": "Наши повозки легко выдержат непогоду.",
    "Some wagons are built for comfort and style.": "Некоторые повозки созданы для удобства и красоты.",
    "Need a wagon that puts comfort first?": "Нужна повозка, где удобство превыше всего?",
    "Looking for wagons? You're exactly where you should be.": "Ищете повозку? Вы пришли по адресу.",
    "A wagon is the best friend of any merchant's.": "Повозка — лучший друг любого торговца.",
    "A sturdy wagon makes all the difference on the road.": "В дороге крепкая повозка решает всё.",
    "\"\"\"'My wagons are always ready for you.'\"": "Мои повозки всегда к вашим услугам.",
    "You know where to find the best wagons.": "Вы знаете, где найти лучшие повозки.",
    "I'm a wagon expert. No one else comes close.": "Я знаток повозок. Никто со мной не сравнится.",
    "\"\"\"'Drop by again whenever you wish.'\"": "Заходите, когда пожелаете.",
    "We need to go and save our people. It's a simple choice.": "Нам нужно спасать наших людей. Выбор простой.",
    "Just don't make a fuss and put it on.": "Не капризничай и просто надень.",
    "There's plenty of fine timber in the nearby woods,": "В ближайшем лесу полно хорошей древесины,",
    "You think you could lend me a hand?": "Может, поможешь мне?",
    "I hope they manage to get some fine timber for me.": "Надеюсь, мне раздобудут хорошей древесины.",
    "I'm in desperate need of your help.": "Мне очень нужна ваша помощь.",
    "Did you actually fetch this just because I was having a moan?": "Вы правда достали это, только потому что я ворчал?",
    "Maybe next time I'll have a go at catching one myself.": "Может, в следующий раз сам попробую поймать.",
    "Spare me!": "Пощади!",
    "Best run while you still can!": "Беги, пока можешь!",
    "Help! Someone!": "Помогите! Кто-нибудь!",
    "I'll take your head as my trophy!": "Твоя голова станет моим трофеем!",
    "I'll return everything I stole!": "Я верну всё, что украл!",
    "It was just once or twice that I... I... I couldn't stop.": "Всего-то раз или два... я... я не смог остановиться.",
    "Mercy, please.": "Пощади, прошу.",
    "Now, who will feed my children?": "Кто же теперь накормит моих детей?",
    "You savage beast!": "Ах ты, зверюга!",
    "That's all I know. I swear.": "Это всё, что я знаю. Клянусь.",
    "Is this judgment from above?": "Неужели это кара свыше?",
    "Come here, you dumb cunt.": "Иди сюда, тупая мразь.",
    "It hurts! Just stop it!": "Больно! Прекрати!",
    "I'm telling you, I don't know anything!": "Говорю же, я ничего не знаю!",
    "You want me to snitch on the boss? Just kill me already!": "Хочешь, чтобы я сдал главаря? Лучше сразу убей!",
    "You think you can make me talk?": "Думаешь, заставишь меня говорить?",
    "I've got nothing to say!": "Мне нечего сказать!",
    "If I talk about the boss, I'm dead.": "Если расскажу про главаря — мне конец.",
    "Yeah! Bloody hell! Stop!": "Ай! Чёрт возьми! Хватит!",
    "Ah! Ah, fucking hell! Stop!": "А! А-а, чёрт побери! Хватит!",
    "I served the Grand General with my unwavering loyalty.": "Я служил Великому генералу с непоколебимой верностью.",
    "I swear! I don't know anything!": "Клянусь! Я ничего не знаю!",
    "I'm telling you, I know nothing!": "Говорю же, я ничего не знаю!",
    "I don't know anything, I swear!": "Я ничего не знаю, клянусь!",
    "I'm as good as dead the moment I blab about the boss!": "Проболтаюсь про главаря — и я покойник!",
    "Beat me all you like. My lips are sealed!": "Бей сколько хочешь. Я буду молчать!",
    "I don't know nothing!": "Ничего я не знаю!",
    "I'm useless! Just let me go!": "Я тебе бесполезен! Просто отпусти!",
    "Come on! Try harder!": "Давай! Старайся лучше!",
    "I've got nothing to tell you.": "Мне нечего тебе сказать.",
    "You want me to rat on the boss? I'll lose my head if I do.": "Сдать главаря? Да мне за это голову снимут.",
    "Hit me all you like. I ain't talking.": "Бей сколько влезет. Я ничего не скажу.",
    "I can't tell you shit.": "Ни хрена я тебе не скажу.",
    "Don't kill me! That's all I ask.": "Не убивай меня! Больше ни о чём не прошу.",
    "I'll take your head for stealing them from me.": "Я сниму с тебя голову за то, что ты украл их у меня.",
    "You're right! I did what I had to do to keep myself fed!": "Да, ты прав! Я делал, что нужно, чтобы прокормиться!",
    "Will you let me go if I return everything?": "Отпустишь, если я всё верну?",
    "Are you taking me away?": "Ты меня забираешь?",
    "I did what I had to do to survive.": "Я делал то, что нужно, чтобы выжить.",
    "At least I never killed anyone.": "Я хотя бы никого не убивал.",
    "I only did it because I was hungry!": "Я сделал это только от голода!",
    "Don't beat me!": "Не бей меня!",
    "If I've wronged you, somehow I'll make it right.": "Если я перед тобой виноват, я всё исправлю.",
    "I'll give you this!": "Вот, возьми это!",
    "What did I do to you?": "Что я тебе сделал?",
    "It hurts! I said it hurts!": "Больно! Я сказал, больно!",
    "Don't pretend you've never done wrong!": "Не притворяйся, будто сам никогда не грешил!",
    "Watch it! Hands off my treasure!": "Осторожно! Руки прочь от моих сокровищ!",
    "I couldn't hold it in. What else was I supposed to do?": "Я не мог больше терпеть. Что мне было делать?",
    "I can't believe they put a bounty on me for taking a piss.": "Поверить не могу — награда за мою голову из-за того, что я отлил!",
    "I never did it out on an open street.": "Я никогда не делал этого прямо на улице.",
    "How dare you cause trouble in the House of Healing!": "Как ты смеешь буянить в лечебнице!",
    "We've got another lunatic here!": "У нас тут ещё один псих!",
    "I'll give you everything I've got. Just let me off the hook this time.": "Отдам всё, что есть. Только отпусти на этот раз.",
    "No more, please.": "Хватит, прошу.",
    "Maybe you're the thief, and you're just placing the blame on me!": "Может, это ты вор, а сваливаешь всё на меня!",
    "Oh, why are you doing this?": "Ох, зачем ты это делаешь?",
    "I'm telling you, everything in my bag is confiscated, not stolen.": "Говорю же, всё в моей сумке конфисковано, а не украдено.",
    "What do you think you're doing now?": "Ты что это сейчас творишь?",
    "Did you see me stealing? Got any proof?": "Ты видел, как я краду? Доказательства есть?",
    "I've got some good stuff hidden away. I'll give it to you.": "У меня кое-что припрятано. Отдам тебе.",
    "I could eat a horse. Not one of mine, of course.": "Я бы съел коня. Не своего, конечно.",
    "I've been waiting all day to see your stock.": "Я весь день ждал, чтобы взглянуть на твой товар.",
    "Get on with it, will ya?": "Давай уже, а?",
}

# короткие: решает длина оригинала (≤ 1,3 с — это и правда только это слово/стон)
SHORT = {
    "Gah!": '-', "Ugh!": '-', "Ah! Oh!": '-', "Mmm! Ugh!": '-', "Ugh.": '-', "Ugh! Ugh!": '-', "you": '-',
    "Ha ha ha!": '-', "Grrrr": '-',
    "Please!": "Прошу!", "You fool!": "Глупец!", "You can't!": "Не смей!", "Move faster!": "Быстрее!",
    "Die!": "Сдохни!", "Stop!": "Хватит!",
}
SHORT_MAX = 1.3


def short_key(h):
    if h.startswith('Grrrr'):
        return 'Grrrr'
    return h if h in SHORT else None


def main():
    dry = '--проба' in sys.argv
    rows = list(csv.reader(open(os.path.join(O.DONE, 'звук-субтитры.tsv'), encoding='utf-8'),
                           delimiter='\t', quoting=csv.QUOTE_NONE))[1:]
    fix = {(r['ключ'], r['голос']) for r in csv.DictReader(open(FIX, encoding='utf-8'), delimiter='\t')}
    man = O.manual_set()
    tmp = os.path.join(O.BIN, 'dur.wav')
    os.makedirs(O.BIN, exist_ok=True)
    out, used, why_skip = [], set(), {}
    for r in rows:
        if float(r[0]) >= 0.6 or r[2].startswith(FICT) or (r[3], r[2]) in fix or (r[2], r[3]) in man:
            continue
        pack, v, k, sub, h = r[1], r[2], r[3], r[4], r[5].strip()
        ru = None
        if h in T:
            ru = T[h]; used.add(h)
        else:
            sk = short_key(h)
            if sk:
                used.add(h)
                O.decode(O.wem_path(pack, v, k), tmp)
                a, sr = O.load(tmp)
                dur = len(a) / sr
                if dur <= SHORT_MAX:
                    ru = SHORT[sk]
                else:
                    why_skip[(v, k)] = 'длинный звук %.1f с при «%s»' % (dur, h)
        if ru is None:
            continue
        out.append((pack, k, v, ru, 'перевод по звуку: ' + h.replace('"', '').replace("'", '')[:80]))
    miss = [h for h in list(T) + list(SHORT) if h not in used and h != 'Grrrr']
    O.say('правок: %d (стон «-»: %d), не нашлось в отчёте: %d' % (len(out), sum(1 for o in out if o[3] == '-'), len(miss)))
    for m in miss:
        O.say('  нет: ' + m)
    for kv, w in why_skip.items():
        O.say('  пропуск %s %s: %s' % (kv[0], kv[1], w))
    if dry:
        for o in out[:15]:
            O.say('  ', o)
        return
    with open(FIX, 'a', encoding='utf-8', newline='') as f:
        wr = csv.writer(f, delimiter='\t', quoting=csv.QUOTE_NONE, escapechar='\\')
        for pack, k, v, ru, why in out:
            wr.writerow([k, v, ru, why])
    with open(KEYS, 'w', encoding='utf-8') as f:
        for pack, k, v, ru, why in out:
            f.write('%s\t%s\t%s\n' % (pack, v, k))
    O.say('записано в текст-правки.tsv; ключи — ' + KEYS)


OLD = os.path.join(O.BIN, 'перевод-по-звуку')


def pairs():
    return [ln.rstrip('\n').split('\t') for ln in open(KEYS, encoding='utf-8') if ln.strip()]


def take_out():
    """Прежние .ogg этих реплик — в Корзину (генератор сделает заново, «-» останутся без нашего звука)."""
    n = 0
    for pack, v, k in pairs():
        src = O.ogg_path(v, k)
        if os.path.exists(src):
            dst = os.path.join(OLD, v, k + '.ogg')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
            n += 1
    with open(os.path.join(O.BIN, 'перевод-ключи.txt'), 'w', encoding='utf-8') as f:
        f.write(','.join(sorted({k for _, _, k in pairs()})))
    O.say('убрано прежних: %d' % n)


def listen(n=24):
    """Прослушка: было / стало / оригинал — в Примеры\\Прослушка 03.12\\Перевод по звуку."""
    import random
    import shutil
    fix = {(r['ключ'], r['голос']): r for r in csv.DictReader(open(FIX, encoding='utf-8'), delimiter='\t')}
    ps = [p for p in pairs() if os.path.exists(O.ogg_path(p[1], p[2]))]
    random.seed(3)
    pick = random.sample(ps, min(n, len(ps)))
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Перевод по звуку')
    os.makedirs(out, exist_ok=True)
    lst = []
    for i, (pack, v, k) in enumerate(pick, 1):
        r = fix[(k, v)]
        base = '%02d %s' % (i, O.safe(r['текст'], 36))
        O.decode(O.wem_path(pack, v, k), os.path.join(out, base + ' — оригинал.wav'))
        shutil.copy(O.ogg_path(v, k), os.path.join(out, base + ' — стало.ogg'))
        old = os.path.join(OLD, v, k + '.ogg')
        if os.path.exists(old):
            shutil.copy(old, os.path.join(out, base + ' — было.ogg'))
        lst.append('%02d  %s\n    звук: %s\n    стало: %s' % (i, v, r['почему'].replace('перевод по звуку: ', ''), r['текст']))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write('\n'.join(lst) + '\n')
    miss = sum(1 for p in pairs() if not os.path.exists(O.ogg_path(p[1], p[2])))
    O.say('прослушка: %d пар; без нашего звука (стоны «-» и неудачи): %d' % (len(pick), miss))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--убрать' in sys.argv:
        take_out()
    elif '--прослушка' in sys.argv:
        listen()
    else:
        main()
