# -*- coding: utf-8 -*-
"""Проба других моделей озвучки на 15 репликах (25.11.2026).

Anatoly в игре слышит неправильную интонацию примерно в половине реплик.
Сравниваем на одних и тех же фразах:
  0 оригинал (английский)      — из архива игры
  1 сейчас в игре              — F5, образец персонажа (громкие фразы)
  2 F5 по реплике              — F5, образец = английский оригинал ЭТОЙ ЖЕ реплики
  3 Chatterbox                 — Chatterbox Multilingual V3 (MIT), образец персонажа
  4 Qwen                       — Qwen3-TTS 1.7B Base (Apache-2.0), образец персонажа
Шаги (каждый в своём окружении — у моделей несовместимые библиотеки):
  .venv-gpu\\python        проба_моделей.py подготовка   (оригиналы, ударения, F5)
  .venv-chatterbox\\python проба_моделей.py chatterbox
  .venv-qwen\\python       проба_моделей.py qwen
  .venv-gpu\\python        проба_моделей.py сборка       (общий файл для прослушивания)
Пишет в голоса-клон\\сравнение\\модели\\. В игру ничего не пишет.
"""
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
OUT = os.path.join(ROOT, 'голоса-клон', 'сравнение', 'модели')
LIST = os.path.join(OUT, 'список.tsv')
DONE = os.path.join(ROOT, 'дубляж-готово')
REFS = os.path.join(ROOT, 'дубляж-образцы')

# (голос, ключ) — разные персонажи и настроения: крик, спокойно, вопрос
LINES = [
    ('unique_kliff', 'caliburn_boss_0400_player_00023'),
    ('unique_kliff', 'greymanecamp_0600_player_00024'),
    ('unique_kliff', 'faction_scholarstoneinstitute_1400_player_00004'),
    ('unique_oongka', 'aidialogstringinfogroup_criminal_02721'),
    ('unique_oongka', 'aidialogstringinfo_affinity_riding_51080'),
    ('unique_damian', 'faction_scholarstoneinstitute_1700_player_00014'),
    ('unique_damian', 'imp_banquet_1600_npc_01_00011'),
    ('unique_witch_elowen', 'funcnpc_witchstore_wisdom_shopnpc_00043'),
    ('unique_witch_elowen', 'aidialogstringinfogroup_bindback_41499'),
    ('unique_nairah', 'ludvig_boss_6600_npc_00_00007'),
    ('unique_nairah', 'aidialogstringinfogroup_warning_38030'),
    ('unique_yann', 'greymanecamp_0300_globalgametrack_00045'),
    ('nhm_adult_citizen_3', 'questdialog_pywel_akapen_01694'),
    ('nhw_adult_citizen_2', 'questdialog_faction_00809'),
    ('nhm_adult_soldier_3', 'aidialogstringinfo_battlestart_graymane_44376'),
]
NAMES = {'unique_kliff': 'Клифф', 'unique_oongka': 'Унгка', 'unique_damian': 'Дамиан',
         'unique_witch_elowen': 'ведьма', 'unique_nairah': 'Наира', 'unique_yann': 'Янн',
         'nhm_adult_citizen_3': 'горожанин', 'nhw_adult_citizen_2': 'горожанка',
         'nhm_adult_soldier_3': 'солдат'}
VOWELS = 'аеёиоуыэюяАЕЁИОУЫЭЮЯ'


def folder(i, v):
    return os.path.join(OUT, '%02d %s' % (i + 1, NAMES[v]))


def rows():
    return list(csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t'))


def acute(stressed):
    """RUAccent «+а» → «а́» (так размечен русский у Chatterbox)."""
    out, i = [], 0
    while i < len(stressed):
        if stressed[i] == '+' and i + 1 < len(stressed) and stressed[i + 1] in VOWELS:
            out.append(stressed[i + 1] + '́'); i += 2
        else:
            out.append(stressed[i].replace('+', '')); i += 1
    return ''.join(out)


def step_prepare():
    """Оригиналы, ударения, F5 «сейчас» (копия) и F5 по реплике."""
    import contextlib
    import io
    import shutil
    import numpy as np
    import soundfile as sf
    import генератор as G       # RUAccent, F5, длины — как в настоящем дубляже
    import архив as A
    from образцы_голосов import decode
    from образец_f5 import clean_en
    from сопоставить import load_lines
    from ruaccent import RUAccent
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    os.makedirs(OUT, exist_ok=True)
    en = load_lines(A.EN)
    ru = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    tts = G.Model().load()
    quiet = lambda *a, **k: None    # noqa: E731
    out = []
    for i, (v, k) in enumerate(LINES):
        d = folder(i, v)
        os.makedirs(d, exist_ok=True)
        e = by_stem[(v + '_' + k).lower()]
        orig = os.path.join(d, '0 оригинал.wav')
        decode(e, orig)
        shutil.copyfile(os.path.join(DONE, v, k + '.ogg'), os.path.join(d, '1 сейчас в игре.ogg'))
        text = G.clean_ru(ru[k]['текст'])
        stressed = G.fix_vse(text, acc.process_all(text))
        en_text = clean_en(en[k][1])
        game = sf.info(orig).duration
        # F5 по реплике: образец — английский оригинал этой же фразы и его текст
        ref_file, ref_text = preprocess_ref_audio_text(orig, en_text, show_info=quiet)
        ref_len = sf.info(ref_file).duration
        t = time.time()
        with contextlib.redirect_stdout(io.StringIO()):
            wav, sr, _ = tts.infer(ref_file=ref_file, ref_text=ref_text, gen_text=stressed, seed=42,
                                   show_info=quiet, progress=None,
                                   fix_duration=ref_len + G.target_seconds(game, stressed))
        wav = G.trim(np.asarray(wav, dtype='float32'), sr)
        sf.write(os.path.join(d, '2 F5 по реплике.wav'), wav, sr)
        print('%2d %-10s F5 %.1f с  %s' % (i + 1, NAMES[v], time.time() - t, stressed), flush=True)
        out.append([i + 1, v, k, en_text, text, stressed, '%.2f' % game])
    with open(LIST, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['N', 'голос', 'ключ', 'английский', 'текст', 'ударения', 'длина'])
        w.writerows(out)
    with open(os.path.join(OUT, 'тексты.txt'), 'w', encoding='utf-8') as f:
        f.write('В каждой папке: 0 оригинал, 1 сейчас в игре, 2 F5 по реплике, 3 Chatterbox, 4 Qwen.\n'
                'Всё подряд — «все варианты.mp3» (у каждой фразы тот же порядок).\n\n')
        for n, v, k, e_t, t, s, g in out:
            f.write('%d. %s\n   EN: %s\n   RU: %s\n\n' % (n, NAMES[v], e_t, t))


def char_ref(v):
    d = os.path.join(REFS, v)
    return os.path.join(d, 'ref.wav'), open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()


def step_chatterbox():
    import numpy as np
    import soundfile as sf
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device=torch.device('cuda'), t3_model='v3')
    for r in rows():
        i = int(r['N']) - 1
        ref, _ = char_ref(r['голос'])
        torch.manual_seed(42)
        t = time.time()
        # cfg_weight=0 — README: образец на другом языке, меньше чужого акцента
        wav = m.generate(acute(r['ударения']), language_id='ru', audio_prompt_path=ref,
                         exaggeration=0.5, cfg_weight=0.0)
        sf.write(os.path.join(folder(i, r['голос']), '3 Chatterbox.wav'),
                 np.asarray(wav.squeeze().cpu(), dtype='float32'), m.sr)
        print('%2d Chatterbox %.1f с' % (i + 1, time.time() - t), flush=True)


def step_qwen():
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    from huggingface_hub import snapshot_download
    path = snapshot_download('Qwen/Qwen3-TTS-12Hz-1.7B-Base', local_files_only=True)
    m = Qwen3TTSModel.from_pretrained(path, device_map='cuda:0', dtype=torch.bfloat16)
    langs = m.model.get_supported_languages() if hasattr(m.model, 'get_supported_languages') else None
    lang = next((l for l in (langs or []) if l.lower().startswith('russian')), 'Russian')
    print('языки:', langs, '→', lang, flush=True)
    for r in rows():
        i = int(r['N']) - 1
        ref, ref_text = char_ref(r['голос'])
        torch.manual_seed(42)
        t = time.time()
        wavs, sr = m.generate_voice_clone(text=r['текст'], language=lang, ref_audio=ref, ref_text=ref_text)
        sf.write(os.path.join(folder(i, r['голос']), '4 Qwen.wav'), np.asarray(wavs[0], dtype='float32'), sr)
        print('%2d Qwen %.1f с' % (i + 1, time.time() - t), flush=True)


def step_join():
    """Всё подряд в один mp3: у каждой фразы оригинал → 4 варианта, паузы между."""
    import subprocess
    import numpy as np
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    SR = 48000
    names = ['0 оригинал.wav', '1 сейчас в игре.ogg', '2 F5 по реплике.wav', '3 Chatterbox.wav', '4 Qwen.wav']
    parts = []
    for r in rows():
        d = folder(int(r['N']) - 1, r['голос'])
        for n in names:
            p = os.path.join(d, n)
            if not os.path.exists(p):
                continue
            w, sr = sf.read(p, dtype='float32', always_2d=True)
            w = w.mean(axis=1)
            if sr != SR:
                g = gcd(sr, SR)
                w = resample_poly(w, SR // g, sr // g).astype('float32')
            w = w / max(np.abs(w).max(), 1e-6) * 0.8      # одна громкость — сравнивать честно
            parts += [w, np.zeros(int(SR * 0.7), 'float32')]
        parts.append(np.zeros(int(SR * 1.3), 'float32'))
    tmp = os.path.join(OUT, 'все.wav')
    sf.write(tmp, np.concatenate(parts), SR)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-b:a', '160k',
                    os.path.join(OUT, 'все варианты.mp3')], check=True)
    os.remove(tmp)


if __name__ == '__main__':
    {'подготовка': step_prepare, 'chatterbox': step_chatterbox, 'qwen': step_qwen,
     'сборка': step_join}[sys.argv[1]]()
