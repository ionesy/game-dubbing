# Перевод по звуку (03.12.2026): 747 реплик, где актёр говорит не то, что в субтитре, — переозвучка по новому тексту
# (дубляж\текст-правки.tsv, «перевод по звуку»). Ждёт конца ночной задачи (одна видеокарта), потом:
# убирает прежние .ogg в Корзину → генератор (игра, DLC) → прослушка «было/стало/оригинал».
# Остановить: «Стоп» на шкале или закрыть окно. Продолжить — запустить снова, готовое пропускается.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$tool = "$r\дубляж\улучшения\перевод_по_звуку.py"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\perevod-po-zvuku.status.json"
$stop = "$r\дубляж-готово\СТОП"
$prog = "$r\дубляж-готово\прогресс.txt"
$log = "$r\дубляж-готово\перевод-по-звуку.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Дубляж — перевод по звуку'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function Say([string]$s) { Write-Host $s; Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm ') + $s) -Encoding UTF8 }

Start-Shkala -File $status -Title 'Дубляж — перевод по звуку' -StopFile $stop
# 1. ждать ночную задачу
$night = "$PSScriptRoot\nochnye-uluchsheniya.status.json"
while ($true) {
    if (Test-Path $stop) { Remove-Item $stop; Stop-Shkala stopped; exit }
    $busy = $false
    if (Test-Path $night) {
        try {
            $j = Get-Content $night -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($j.state -eq 'running' -or $j.state -eq 'paused') { if (Get-Process -Id $j.pid -ErrorAction SilentlyContinue) { $busy = $true } }
        } catch { $busy = $true }
    }
    if (-not $busy) { break }
    Set-Shkala @{ state = 'paused'; percent = 0; note = 'ждёт ночную задачу'; detail = 'очередь: после ночных улучшений' }
    Start-Sleep 60
}
Say '=== старт: убираю прежние версии'
Set-Shkala @{ state = 'running'; note = ''; percent = 0; detail = 'убираю прежние версии' }
if (-not (Test-Path "D:\Claude\Корзина\дубляж-улучшения\перевод-ключи.txt")) {
    & $py $tool --убрать 2>&1 | ForEach-Object { Say "$_" }
}
$env:DUB_KEYS = '@D:\Claude\Корзина\дубляж-улучшения\перевод-ключи.txt'

$end = 'done'
$i = 0
foreach ($pack in @('', 'dlc')) {
    $i++
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    Say ('=== ' + $name)
    do {
        & $py "$r\дубляж\генератор.py" 2>&1 | ForEach-Object {
            $s = "$_"
            if ($s -match '^\s*([\d.]+)%') {
                $pc = [double]::Parse($matches[1], $inv)
                $detail = $name; $eta = ''
                if (Test-Path $prog) {
                    $t = Get-Content $prog -Raw -Encoding UTF8
                    if ($t -match 'Готово (\d+) из (\d+)') { $detail = ('{0}: {1} из {2}' -f $name, $matches[1], $matches[2]) }
                    if ($t -match 'примерно (\d+) мин') { $eta = Format-ShkalaEta ([double]$matches[1]) }
                }
                Set-Shkala @{ state = 'running'; note = ''; percent = [math]::Round(($i - 1) * 50 + $pc / 2, 1); detail = $detail; eta = $eta }
            } elseif ($s -match 'пауза') { Set-Shkala @{ state = 'paused'; note = 'запущена игра' } }
            elseif ($s -match 'продолжаю') { Set-Shkala @{ state = 'running'; note = '' } }
            if ($s -match 'реплик \d+|готово|пауза|остановлено|перезапуск|ошибка|Error|Traceback') { Say $s }
        }
        $code = $LASTEXITCODE
        if ($code -eq 3) { Say '--- перезапуск с чистой памятью ---'; Start-Sleep 5 }
    } while ($code -eq 3)
    if ((Test-Path $stop) -or ((Get-Content "$r\дубляж-готово\журнал.txt" -Tail 1 -Encoding UTF8) -match 'остановлено')) { $end = 'stopped'; break }
    if ($code -ne 0) { $end = 'error'; break }
}
if ($end -eq 'done') {
    Set-Shkala @{ percent = 99; detail = 'прослушка было/стало/оригинал' }
    & $py $tool --прослушка 2>&1 | ForEach-Object { Say "$_" }
}
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })
