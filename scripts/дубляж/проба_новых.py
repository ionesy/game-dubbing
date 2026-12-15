# -*- coding: utf-8 -*-
"""Проба новых моделей озвучки на тех же 15 репликах, что и 25.11.2026 (12.12.2026).

В каждой папке фразы:
  0 оригинал (англ)   — из копии оригинал-англ\\
  1 сейчас в игре     — наш F5 (дубляж-готово)
  2 VoxCPM2 А         — образец = английский оригинал этой же реплики + его текст (интонация оригинала)
  3 VoxCPM2 Б         — только тембр: общий образец персонажа, интонацию модель строит сама
  4 CosyVoice3 А      — образец = оригинал этой реплики + его текст (zero-shot)
  5 CosyVoice3 Б      — тот же образец, режим «другой язык» (cross_lingual, без текста образца)
Шаги, каждый в своём окружении:
  .venv-gpu\\python       проба_новых.py подготовка   (оригиналы, текст, ударения)
  .venv-voxcpm\\python    проба_новых.py voxcpm
  .venv-cosyvoice\\python проба_новых.py cosyvoice
  .venv-gpu\\python       проба_новых.py сборка       (Whisper-проверка, длины, общий mp3)
В игру ничего не пишет. Ход — строки «ШКАЛА …» для jobs\\modeli.ps1.
"""
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('HF_HOME', os.path.join(ROOT, 'голоса', 'hf'))
OUT = os.path.join(ROOT, 'Примеры', 'Новые модели 12.12')
LIST = os.path.join(OUT, 'список.tsv')
DONE = os.path.join(ROOT, 'дубляж-готово')
REFS = os.path.join(ROOT, 'дубляж-образцы')
VOWELS = 'аеёиоуыэюяАЕЁИОУЫЭЮЯ'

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
NAMES = {'unique_kliff': 'Клифф', 'unique_oongka': 'Оонгка', 'unique_damian': 'Дамиан',
         'unique_witch_elowen': 'ведьма', 'unique_nairah': 'Наира', 'unique_yann': 'Янн',
         'nhm_adult_citizen_3': 'горожанин', 'nhw_adult_citizen_2': 'горожанка',
         'nhm_adult_soldier_3': 'солдат'}
FILES = ['0 оригинал (англ).wav', '1 сейчас в игре.ogg', '2 VoxCPM2 А.wav', '3 VoxCPM2 Б.wav',
         '4 CosyVoice3 А.wav', '5 CosyVoice3 Б.wav', '6 FireRedTTS2 А.wav', '7 FireRedTTS2 Б.wav']


def bar(i, n, what, t0):
    el = time.time() - t0
    eta = '' if not i else '~%d мин' % max(1, round(el / i * (n - i) / 60))
    print('ШКАЛА %.1f|%s|%s' % (100.0 * i / n, what, eta), flush=True)


def folder(i, v):
    return os.path.join(OUT, '%02d %s' % (i + 1, NAMES[v]))


def rows():
    return list(csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t'))


def char_ref(v):
    d = os.path.join(REFS, v)
    return os.path.join(d, 'ref.wav'), open(os.path.join(d, 'ref.txt'), encoding='utf-8').read().strip()


def plain(stressed):
    """RUAccent «+а» → без знаков, но «ё» остаётся (новые модели «+» не понимают)."""
    return stressed.replace('+', '')


def patch_torchaudio():
    """torchaudio 2.11 читает звук через torchcodec, а тому нужны DLL FFmpeg — подменяем на soundfile."""
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio

    def _load(path, *a, **k):
        w, sr = sf.read(path, dtype='float32', always_2d=True)
        return torch.from_numpy(np.ascontiguousarray(w.T)), sr

    def _save(path, wav, sr, *a, **k):
        sf.write(path, wav.detach().cpu().numpy().T, sr)
    torchaudio.load, torchaudio.save = _load, _save


def step_prepare():
    import shutil
    import soundfile as sf
    import генератор as G
    import архив as A
    from образцы_голосов import decode
    from образец_f5 import clean_en
    from сопоставить import load_lines
    from ruaccent import RUAccent
    os.makedirs(OUT, exist_ok=True)
    en = load_lines(A.EN)
    ru = {r['ключ']: r for r in csv.DictReader(open(os.path.join(HERE, A.LINES), encoding='utf-8'), delimiter='\t')}
    files, _ = A.read_pamt(A.VOICE)
    by_stem = {f['path'].split('/')[-1][:-4].lower(): f for f in files if f['path'].endswith('.wem')}
    acc = RUAccent()
    acc.load(omograph_model_size='turbo3.1', use_dictionary=True, tiny_mode=False)
    G.fix_onnx_inputs(acc)
    female = G.female_voices()
    out = []
    for i, (v, k) in enumerate(LINES):
        d = folder(i, v)
        os.makedirs(d, exist_ok=True)
        orig = os.path.join(d, FILES[0])
        decode(by_stem[(v + '_' + k).lower()], orig)
        shutil.copyfile(os.path.join(DONE, v, k + '.ogg'), os.path.join(d, FILES[1]))
        r = dict(ru[k]); r['голос'] = v
        text = G.ru_text(r, female)
        stressed = G.fix_vse(text, acc.process_all(text))
        out.append([i + 1, v, k, clean_en(en[k][1]), text, stressed, plain(stressed),
                    '%.2f' % sf.info(orig).duration])
        print('%2d %-10s %s' % (i + 1, NAMES[v], stressed), flush=True)
    with open(LIST, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['N', 'голос', 'ключ', 'английский', 'текст', 'ударения', 'для_моделей', 'длина'])
        w.writerows(out)


def step_voxcpm():
    import numpy as np
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM
    m = VoxCPM.from_pretrained('openbmb/VoxCPM2', load_denoiser=False)
    sr = m.tts_model.sample_rate
    rs = rows()
    t0 = time.time()
    for n, r in enumerate(rs):
        d = folder(int(r['N']) - 1, r['голос'])
        orig = os.path.join(d, FILES[0])
        bar(n, len(rs), 'VoxCPM2: фраза %d из %d' % (n + 1, len(rs)), t0)
        torch.manual_seed(42)
        a = m.generate(text=r['для_моделей'], prompt_wav_path=orig, prompt_text=r['английский'],
                       reference_wav_path=orig, cfg_value=2.0, inference_timesteps=10)
        sf.write(os.path.join(d, FILES[2]), np.asarray(a, dtype='float32'), sr)
        ref, _ = char_ref(r['голос'])
        torch.manual_seed(42)
        b = m.generate(text=r['для_моделей'], reference_wav_path=ref, cfg_value=2.0, inference_timesteps=10)
        sf.write(os.path.join(d, FILES[3]), np.asarray(b, dtype='float32'), sr)
        print('%2s VoxCPM2 %.1f с' % (r['N'], time.time() - t0), flush=True)
    bar(1, 1, 'VoxCPM2 готово', t0)


def step_cosyvoice():
    import torch
    import torchaudio
    patch_torchaudio()
    cv = os.path.join(ROOT, 'инструменты', 'CosyVoice')
    sys.path.insert(0, cv)
    sys.path.insert(0, os.path.join(cv, 'third_party', 'Matcha-TTS'))
    from huggingface_hub import snapshot_download
    from cosyvoice.cli.cosyvoice import AutoModel
    path = snapshot_download('FunAudioLLM/Fun-CosyVoice3-0.5B-2512', local_files_only=True)
    m = AutoModel(model_dir=path)
    pre = 'You are a helpful assistant.<|endofprompt|>'
    rs = rows()
    t0 = time.time()

    def save(gen, dst):
        parts = [j['tts_speech'] for j in gen]
        torchaudio.save(dst, torch.cat(parts, dim=1).cpu(), m.sample_rate)

    for n, r in enumerate(rs):
        d = folder(int(r['N']) - 1, r['голос'])
        orig = os.path.join(d, FILES[0])
        bar(n, len(rs), 'CosyVoice3: фраза %d из %d' % (n + 1, len(rs)), t0)
        torch.manual_seed(42)
        save(m.inference_zero_shot(r['для_моделей'], pre + r['английский'], orig, stream=False),
             os.path.join(d, FILES[4]))
        torch.manual_seed(42)
        save(m.inference_cross_lingual(pre + r['для_моделей'], orig, stream=False), os.path.join(d, FILES[5]))
        print('%2s CosyVoice3 %.1f с' % (r['N'], time.time() - t0), flush=True)
    bar(1, 1, 'CosyVoice3 готово', t0)


def step_firered():
    """FireRedTTS2 (12.12.2026): А — образец = оригинал этой реплики + его текст, Б — общий образец персонажа."""
    import numpy as np
    import soundfile as sf
    import torch
    patch_torchaudio()
    sys.path.insert(0, os.path.join(ROOT, 'инструменты', 'FireRedTTS2'))
    from huggingface_hub import snapshot_download
    from fireredtts2.fireredtts2 import FireRedTTS2
    import glob  # скачан не весь репозиторий (без llm_posttrain) — local_files_only его не отдаёт
    path = glob.glob(os.path.join(os.environ['HF_HOME'], 'hub', 'models--FireRedTeam--FireRedTTS2', 'snapshots', '*'))[0]
    m = FireRedTTS2(pretrained_dir=path, gen_type='monologue', device='cuda', use_bf16=True)
    rs = rows()
    t0 = time.time()
    for n, r in enumerate(rs):
        d = folder(int(r['N']) - 1, r['голос'])
        orig = os.path.join(d, FILES[0])
        bar(n, len(rs), 'FireRedTTS2: фраза %d из %d' % (n + 1, len(rs)), t0)
        ref, ref_text = char_ref(r['голос'])
        for dst, pw, pt in ((FILES[6], orig, r['английский']), (FILES[7], ref, ref_text)):
            torch.manual_seed(42)
            with torch.inference_mode():
                a = m.generate_monologue(text=r['для_моделей'], prompt_wav=pw, prompt_text=pt)
            sf.write(os.path.join(d, dst), a.float().cpu().numpy().reshape(-1), 24000)
        print('%2s FireRedTTS2 %.1f с' % (r['N'], time.time() - t0), flush=True)
    bar(1, 1, 'FireRedTTS2 готово', t0)


def step_join(only=None, mp3='все варианты.mp3', txt='тексты.txt'):
    """Whisper-проверка и длины → тексты.txt; всё подряд → «все варианты.mp3»."""
    import subprocess
    import numpy as np
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    import проверка as P
    asr = P.Asr()
    SR = 48000
    parts, notes = [], []
    for r in rows():
        d = folder(int(r['N']) - 1, r['голос'])
        line = ['%s. %s  (оригинал %s с)' % (r['N'], NAMES[r['голос']], r['длина']),
                '   EN: ' + r['английский'], '   RU: ' + r['текст']]
        for n in (only or FILES):
            p = os.path.join(d, n)
            if not os.path.exists(p):
                continue
            w, sr = sf.read(p, dtype='float32', always_2d=True)
            w = w.mean(axis=1)
            if n[0] != '0':
                heard = asr([P.load16(p)])[0].strip()
                bad = P.judge(r['текст'], heard)
                line.append('   %-20s %4.1f с  %s%s' % (n.rsplit('.', 1)[0], len(w) / sr,
                                                        ('[' + bad + '] ') if bad else '', heard))
            if sr != SR:
                g = gcd(sr, SR)
                w = resample_poly(w, SR // g, sr // g).astype('float32')
            w = w / max(np.abs(w).max(), 1e-6) * 0.8
            parts += [w, np.zeros(int(SR * 0.7), 'float32')]
        parts.append(np.zeros(int(SR * 1.3), 'float32'))
        notes.append('\n'.join(line))
    with open(os.path.join(OUT, txt), 'w', encoding='utf-8') as f:
        f.write('Проба новых моделей, 12.12.2026. В каждой папке:\n'
                '  0 оригинал (англ), 1 сейчас в игре (наш F5),\n'
                '  2 VoxCPM2 А — образец = оригинал этой фразы,  3 VoxCPM2 Б — только тембр персонажа,\n'
                '  4 CosyVoice3 А — образец = оригинал этой фразы, 5 CosyVoice3 Б — режим «другой язык».\n'
                'Всё подряд в том же порядке — «все варианты.mp3».\n'
                'Ниже: длина и что услышал Whisper ([конец]/[текст]/[начало] — беда по распознаванию).\n\n')
        f.write('\n\n'.join(notes) + '\n')
    tmp = os.path.join(OUT, 'все.wav')
    sf.write(tmp, np.concatenate(parts), SR)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-b:a', '160k',
                    os.path.join(OUT, mp3)], check=True)
    os.remove(tmp)
    print('готово', OUT, flush=True)


if __name__ == '__main__':
    {'подготовка': step_prepare, 'voxcpm': step_voxcpm, 'cosyvoice': step_cosyvoice, 'firered': step_firered,
     'сборка': step_join,
     'сборка-firered': lambda: step_join([FILES[0], FILES[1], FILES[6], FILES[7]],
                                         'FireRedTTS2 — сравнение.mp3', 'FireRedTTS2 — тексты.txt'),
     }[sys.argv[1]]()
