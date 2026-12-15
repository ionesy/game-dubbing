# -*- coding: utf-8 -*-
"""Раскладывает сравнение моделей по отдельным файлам.

голоса-клон\\сравнение\\<NN Персонаж>\\
  0 оригинал (английский).mp3, 1 XTTS.mp3, 2 ESpeech.mp3, 3 F5-TTS Russian.mp3
В каждом файле модели — те же 3 русские реплики подряд, тишина в начале обрезана.
"""
import glob
import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLON = os.path.join(ROOT, 'голоса-клон')
OUT = os.path.join(CLON, 'сравнение')

VOICES = [('unique_kliff', 'Клифф'), ('unique_oongka', 'Оонгка'), ('unique_yann', 'Янн'),
          ('unique_damian', 'Дамиан'), ('unique_nairah', 'Наира'),
          ('unique_witch_elowen', 'Ведьма Элоуэн'), ('nhm_adult_citizen_2', 'Горожанин'),
          ('nhw_adult_citizen_9', 'Горожанка')]
# game — те же 3 фразы, как они звучат в игре сейчас (с модом SynthVoice);
# en — образец, с которого клонировали (другие фразы)
KINDS = [('game', '0 в игре сейчас'), ('ru', '1 XTTS'),
         ('espeech', '2 ESpeech'), ('f5ru', '3 F5-TTS Russian'),
         ('f5fix', '4 F5-TTS Russian - темп как в игре'),
         ('varA', '5 А - чистый образец'), ('varB', '6 Б - чистый образец, быстрее на 8%'),
         ('varC', '7 В - чистый образец, быстрее и на полтона выше'),
         ('ref-clean', '8 чистый образец (английский оригинал)'),
         ('en', '9 образец для клона (другие фразы)')]


def join(files, dst):
    args = ['ffmpeg', '-y', '-loglevel', 'error']
    for f in files:
        args += ['-i', f]
    parts = []
    for i in range(len(files)):
        # обрезать тишину в начале и в конце, привести к одному формату, пауза 0.7 с
        parts.append('[%d:a]aresample=44100,aformat=channel_layouts=mono,'
                     'silenceremove=start_periods=1:start_threshold=-45dB,'
                     'areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                     'apad=pad_dur=0.7[a%d]' % (i, i))
    flt = ';'.join(parts) + ';' + ''.join('[a%d]' % i for i in range(len(files))) + \
        'concat=n=%d:v=0:a=1[out]' % len(files)
    args += ['-filter_complex', flt, '-map', '[out]', '-c:a', 'libmp3lame', '-q:a', '3', dst]
    subprocess.run(args, check=True)


if os.path.isdir(OUT):
    shutil.rmtree(OUT)
for n, (v, name) in enumerate(VOICES, 1):
    d = os.path.join(OUT, '%d %s' % (n, name))
    os.makedirs(d)
    for prefix, label in KINDS:
        files = sorted(glob.glob(os.path.join(CLON, v, prefix + '-*.wav'))) or \
            glob.glob(os.path.join(CLON, v, prefix + '.wav'))
        if files:
            join(files, os.path.join(d, label + '.mp3'))
    print(d)
