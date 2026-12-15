# Голос 54 (DLC nhm_adult_citizen_4) — голос из 36 только на высокие + 56 коротким кличем. Запущена Claude 27.11.2026. Остановить: Ctrl+C или закрыть вкладку.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$out = "D:\Claude\Корзина\проверка-правок\dlc54"
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
$env:DUB_PACK = 'dlc'; $env:DUB_DONE = $out
$env:DUB_KEYS = 'aidialogstringinfo_marryyou_52886'
& $py "$r\дубляж\генератор.py" 2>&1 | Where-Object { $_ -match 'готово|образец|ошибка|Error|Traceback' }
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE -ErrorAction SilentlyContinue
& $py "$r\дубляж\разложить_54.py"
Write-Host '=== всё готово. Вкладку можно закрыть.'