# 13.12.2026: 12 реплик «распознавание» (солдаты 03224/03188, ребёнок) — с текстом образца по звуку.
# Высоту ставим на паузу (генераторы по одному), делаем 12 реплик в Корзину, высоту продолжаем с того же места.
$j = $PSScriptRoot
$r = 'D:\Дубляж\Crimson Desert'
function Show($n) { Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-Command',("Start-Sleep 6; & 'D:\Claude\Шкала процессов\открыть.ps1' -Status '" + "$j\" + $n + ".status.json'") }
New-Item -ItemType File -Force "$r\дубляж-готово\СТОП-p2-vysota" | Out-Null
while ((Get-Content "$j\p2-vysota.status.json" -Raw -Encoding UTF8 | ConvertFrom-Json).state -eq 'running') { Start-Sleep 10 }
Start-Sleep 5
Show 'p3-rasp'; & "$j\modeli.ps1" -Name 'p3-rasp' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Правки: солдаты и ребёнок (12)' -ScriptArgs 'дубляж-готово\п3-распознавание.tsv D:\Claude\Корзина\проверка3'
Remove-Item "$r\дубляж-готово\СТОП-p2-vysota" -ErrorAction SilentlyContinue
Show 'p2-vysota'; & "$j\modeli.ps1" -Name 'p2-vysota' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Исправление: высота тем же голосом (940)' -ScriptArgs 'дубляж-готово\п2-высота.tsv D:\Claude\Корзина\п2-высота'