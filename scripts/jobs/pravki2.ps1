# Проба 53, 56 и сверка правок — запущена Claude 27.11.2026. Остановить: Ctrl+C или закрыть вкладку.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Проба 53, 56 и сверка правок'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
Remove-Item "D:\Claude\Корзина\проверка-правок" -Recurse -Force -ErrorAction SilentlyContinue
Write-Host '--- 1/3: варианты 53 и 56'
& $py "$r\дубляж\проба_53_56.py" 2>&1 | Where-Object { $_ -match 'Гц|готово|Error|Traceback|line \d' }
Write-Host '--- 2/3: генератор с правками — игра'
$env:DUB_DONE = "D:\Claude\Корзина\проверка-правок\игра"
$env:DUB_KEYS = 'aidialogstringinfo_affinity_high_53792,aidialogstringinfo_affinity_high_53266,meetalustain_1100_npc_00_00007'
& $py "$r\дубляж\генератор.py" 2>&1 | Where-Object { $_ -match 'готово|ошибка|Error|Traceback' }
Write-Host '--- 3/3: генератор с правками — DLC'
$env:DUB_PACK = 'dlc'; $env:DUB_DONE = "D:\Claude\Корзина\проверка-правок\dlc"
$env:DUB_KEYS = 'greymanecamp_3300_dlc_npc_02_00072,common_wedding_01_npc_03_00008'
& $py "$r\дубляж\генератор.py" 2>&1 | Where-Object { $_ -match 'готово|ошибка|Error|Traceback' }
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE -ErrorAction SilentlyContinue
& $py "$r\дубляж\сверка_правок.py"
Write-Host '=== всё готово. Вкладку можно закрыть.'