# Пересборка 15.12.2026 (высота, зажёванное, берег, титан, правки): установщик → отпечатки → DMM → архив exe.
$r = "D:\Дубляж\Crimson Desert"
$log = "$r\дубляж-готово\пересборка.log"
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Say '=== старт'
& "$PSScriptRoot\ustanovshik-novaya.ps1"
if (-not ((Get-Content "$r\дубляж-готово\установщик-новая.log" -Tail 1 -Encoding UTF8) -match 'конец: done')) { Say 'установщик: ошибка/стоп'; exit 1 }
$env:PYTHONUTF8 = '1'
& "$r\.venv-gpu\Scripts\python.exe" "$r\дубляж\данные_установщика_заменить.py" 2>&1 | ForEach-Object { Say ("$_") }
if ($LASTEXITCODE -ne 0) { Say 'замена data: ошибка'; exit 1 }
& "$PSScriptRoot\dmm.ps1"
& "$r\.venv-gpu\Scripts\python.exe" "$r\дубляж\архив_раздачи.py" 2>&1 | Where-Object { "$_" -notmatch "^АРХИВ " } | ForEach-Object { Say ("$_") }
Say ('=== конец: ' + (Get-Content "$r\дубляж-готово\dmm.log" -Tail 1 -Encoding UTF8))
