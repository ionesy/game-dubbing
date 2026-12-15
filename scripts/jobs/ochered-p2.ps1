# Исправления по повторной проверке (13.12.2026, Anatoly: «после маленьких правок запускай исправление найденного»).
# Всё — в пробные папки Корзины, в дубляж не пишет: громкость → паузы → английское начало (обрезка) → высота тем же голосом.
$j = $PSScriptRoot
Start-Sleep 20
while ((Get-Content "$j\proverka2-rasp.status.json" -Raw -Encoding UTF8 | ConvertFrom-Json).state -eq 'running') { Start-Sleep 30 }
function Show($n) { Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-Command',("Start-Sleep 6; & 'D:\Claude\Шкала процессов\открыть.ps1' -Status 'D:\Дубляж\Crimson Desert\jobs\" + $n + ".status.json'") }
Show 'p2-gromkost'; & "$j\modeli.ps1" -Name 'p2-gromkost' -Script 'громкость_паузы.py' -Venv '.venv-gpu' -Title 'Исправление: громкость (67)' -ScriptArgs 'громкость дубляж-готово\п2-громкость.txt D:\Claude\Корзина\п2-громкость'
Show 'p2-pauzy'; & "$j\modeli.ps1" -Name 'p2-pauzy' -Script 'громкость_паузы.py' -Venv '.venv-gpu' -Title 'Исправление: паузы (135)' -ScriptArgs 'паузы дубляж-готово\п2-паузы.txt D:\Claude\Корзина\п2-паузы'
Show 'p2-angl'; & "$j\modeli.ps1" -Name 'p2-angl' -Script 'обрезка_англ.py' -Venv '.venv-gpu' -Title 'Исправление: английское начало (100)' -ScriptArgs 'дубляж-готово\п2-англ.txt D:\Claude\Корзина\п2-англ'
Show 'p2-vysota'; & "$j\modeli.ps1" -Name 'p2-vysota' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Исправление: высота тем же голосом (940)' -ScriptArgs 'дубляж-готово\п2-высота.tsv D:\Claude\Корзина\п2-высота'
