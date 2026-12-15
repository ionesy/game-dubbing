# -*- coding: utf-8 -*-
"""Реплики, где в английском оригинале нет слов — только стон, смех, кряхтение (12.12.2026).
Anatoly: «там, где нет слов на английском, уж лучше оставить оригинал». Субтитр у таких бывает со словами
(«Я... не могу ясно мыслить...»), и F5 озвучивал чушь. Признак — Whisper по-английски на оригинале
(англ-звук.tsv, шаг «англ» большой проверки) слышит одни междометия.
  python без_слов.py → дубляж-готово\\большая-проверка\\без-слов.tsv"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import большая_проверка as B     # noqa: E402

INTERJ = re.compile(r'^(a+h*|o+h*|u+h+|u+g+h+|g+a+h+|a+r+g+h*|g+r+h*|h+m+|m+|m+h+m+|h+a+h*|h+e+h*|h+u+h+|o+w+|a+h+e+m+'
                    r'|n+|n+g+h*|w+h+o+a+|e+h+|e+r+|u+m+|h+n+|h+r+m+|p+h+|t+s+k+|e+|s+h+|y+a+h*|w+o+a+h+|h+o+|'
                    r'a+h*a+|g+h+|r+a+h+|r+a+|k+h+|h+r+|u+f+|o+o+f+|h+u+|h+y+a+h*|a+u+g+h+|b+l+e+h+|e+u+g+h+|w+h+e+w+)$')


def nonverbal(heard):
    words = [w for w in re.split(r'[^a-z]+', heard.lower()) if w]
    return bool(words) and all(INTERJ.match(w) for w in words)


def main():
    info = {(r['голос'], r['ключ']): r for r in B.read_tsv(B.LIST)}
    out = []
    for r in B.read_tsv(B.EN_HEARD):
        if r['ошибка'] or not nonverbal(r['слышно']):
            continue
        t = (r['голос'], r['ключ'])
        out.append([r['голос'], r['ключ'], r['слышно'], info[t]['английский'], info[t]['текст']])
    with open(os.path.join(B.OUT, 'без-слов.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['голос', 'ключ', 'слышно в оригинале', 'субтитр EN', 'текст RU'])
        w.writerows(out)
    print('без слов в оригинале:', len(out))


if __name__ == '__main__':
    main()
