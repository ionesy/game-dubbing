r"""Архив для раздачи (08.12.2026): установщик\ → «Crimson Desert - русская озвучка.zip» в папке проекта,
внутри папка «Crimson Desert - русская озвучка». .bin — без сжатия (звук и так сжат), остальное — deflate.
Пишет во временный файл, проверяет testzip и только потом заменяет старый архив."""
import os, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'установщик')
NAME = 'Russian Voice-Over (AI) - Installer (exe)'   # как на Nexus (10.12.2026)
DST = os.path.join(ROOT, NAME + '.zip')
tmp = DST + '.part'
files = []
for d, ds, fs in os.walk(SRC):
    ds[:] = [x for x in ds if not x.startswith('data-')]   # прежние data-до-правок-* в архив не класть
    for f in sorted(fs):
        files.append(os.path.join(d, f))
with zipfile.ZipFile(tmp, 'w', allowZip64=True) as z:
    for i, p in enumerate(files, 1):
        arc = NAME + '/' + os.path.relpath(p, SRC).replace(os.sep, '/')
        z.write(p, arc, compress_type=zipfile.ZIP_STORED if p.endswith('.bin') else zipfile.ZIP_DEFLATED)
        print('АРХИВ %d/%d %s' % (i, len(files), arc), flush=True)
with zipfile.ZipFile(tmp) as z:
    bad = z.testzip()
if bad:
    print('ошибка в архиве: ' + bad); sys.exit(1)
os.replace(tmp, DST)
print('архив готов: %s, %.2f ГБ, testzip без ошибок' % (DST, os.path.getsize(DST) / 2**30), flush=True)