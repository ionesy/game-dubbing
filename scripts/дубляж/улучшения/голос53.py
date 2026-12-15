r"""Голос 53 (nhw_adult_citizen_4, DLC damianstory_1600_dlc_extra_00411) — «Новая эпоха — новый Деменисс!
Да здравствует Деменисс!». Anatoly 03.12.2026: «сейчас» лучше вариантов по крику толпы, но не хватает эмоций,
восклика. «Сейчас» — образец громкая01 («My husband was right about this place!», 306 Гц).
Здесь: дубли тем же голосом по его громким фразам (громкая00/01/03, 03 — «Shame on you!…» 445 Гц),
отбор — чистые по распознаванию, самые возбуждённые (выше тон и шире размах при той же громкости);
плюс «сейчас» выше на 1 и 2 полутона и чуть быстрее. → Примеры\Прослушка 03.12\Голос 53 — восклик."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import общее as O       # noqa: E402

V, K, PACK = 'nhw_adult_citizen_4', 'damianstory_1600_dlc_extra_00411', 'dlc'
REFS = os.path.join(O.ROOT, 'дубляж-образцы-dlc', V)


def main():
    import генератор as G
    import подбор as S
    import soundfile as sf
    out = os.path.join(O.OUT_ROOT, 'Прослушка 03.12', 'Голос 53 — восклик')
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    o = O.decode(O.wem_path(PACK, V, K), os.path.join(out, 'оригинал.wav'))
    ow, osr = O.load(o)
    cur = os.path.join(out, 'сейчас.ogg')
    import shutil
    shutil.copy(O.ogg_path(V, K), cur)
    cw, csr = O.load(cur)
    o_live = O.lively(ow, osr)
    f_cur = S.f0(cw, csr)
    refs = {}
    for line in open(os.path.join(REFS, 'громкие.tsv'), encoding='utf-8'):
        n, f0, t = line.rstrip('\n').split('\t', 2)
        refs[n] = (os.path.join(REFS, n), t, float(f0))
    gen = O.Gen()
    r = {(x['голос'], x['ключ']): x for p, x in O.rows_all()}[(V, K)]
    text = gen.text(r)
    sec = G.target_seconds(len(ow) / osr, gen.stressed(text))
    O.say('53: сейчас %.0f Гц, живость %.2f' % (f_cur, O.live_dist(O.lively(cw, csr), o_live)))
    got = {}
    for n in ('громкая03.wav', 'громкая01.wav', 'громкая00.wav'):
        ref, rt, _ = refs[n]
        for cfg, seed in [(2.0, 7), (3.0, 7), (2.0, 42), (3.0, 42), (2.0, 123), (3.0, 123), (2.0, 2024), (3.0, 5)]:
            O.wait_game(G)
            for wav, sr, c, s in gen.takes(ref, rt, text, sec, [(cfg, seed)]):
                if gen.heard_ok(text.replace('Деменисс', 'Деменис'), wav, sr):
                    continue
                f = S.f0(wav, sr)
                if f > 1.6 * f_cur:          # писк
                    continue
                dist = O.live_dist(O.lively(wav, sr), o_live)
                got.setdefault(n, []).append((dist, f, wav, sr, c, s))
    lst, letters = [], iter('АБВГДЕ')
    for n, take in (('громкая03.wav', 2), ('громкая01.wav', 1), ('громкая00.wav', 1)):
        for dist, f, wav, sr, c, s in sorted(got.get(n, []), key=lambda x: x[0])[:take]:
            L = next(letters)
            sf.write(os.path.join(out, 'вариант %s.ogg' % L), wav, sr, format='OGG', subtype='VORBIS')
            lst.append('%s  образец «%s» — %.0f Гц, живость %.2f (меньше — ближе к оригиналу), cfg %.0f seed %d'
                       % (L, refs[n][1], f, dist, c, s))
    # «сейчас» выше и быстрее
    for semi, tempo in ((1, 1.04), (2, 1.06)):
        L = next(letters)
        ratio = 2 ** (semi / 12)
        sr0 = csr
        flt = 'asetrate=%d,aresample=%d,atempo=%.4f' % (round(sr0 * ratio), sr0, tempo / ratio)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', cur, '-af', flt, '-c:a', 'libvorbis', '-q:a', '6',
                        os.path.join(out, 'вариант %s.ogg' % L)], check=True)
        lst.append('%s  «сейчас», выше на %d полутон%s и быстрее на %d%%' % (L, semi, '' if semi == 1 else 'а',
                                                                         round((tempo - 1) * 100)))
    open(os.path.join(out, 'список.txt'), 'w', encoding='utf-8').write(
        text + '\n«сейчас» — что стоит (по образцу «My husband was right about this place!»).\n\n' + '\n'.join(lst) + '\n')
    O.say('53: ' + '; '.join('%s %d' % (n, len(v)) for n, v in got.items()))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
