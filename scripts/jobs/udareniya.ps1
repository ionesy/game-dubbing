# Правки ударений Anatoly (03.12.2026): 1167 реплик (Деменисс → одно «с», Солум+ен, Пайл+ун, Аз+ериан и др.,
# словарь — генератор.py _WORD_STRESS). Убирает прежние .ogg в Корзину → генератор (игра, DLC) → прослушка
# «было/стало/оригинал» → варианты для 8, 9, 10 и «Умбры». В игру не пишет.
# Остановить: «Стоп» на шкале или закрыть окно. Продолжить — запустить снова, готовое пропускается.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$tool = "$r\дубляж\улучшения\ударения_правки.py"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\udareniya.status.json"
$stop = "$r\дубляж-готово\СТОП"
$prog = "$r\дубляж-готово\прогресс.txt"
$log = "$r\дубляж-готово\ударения.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Дубляж — ударения'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function Say([string]$s) { Write-Host $s; Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm ') + $s) -Encoding UTF8 }

Start-Shkala -File $status -Title 'Дубляж — ударения' -StopFile $stop
Say '=== старт: убираю прежние версии'
Set-Shkala @{ state = 'running'; note = ''; percent = 0; detail = 'убираю прежние версии' }
if (-not (Test-Path "D:\Claude\Корзина\дубляж-улучшения\ударения-ключи.txt")) {
    & $py $tool --убрать 2>&1 | ForEach-Object { Say "$_" }
}
$env:DUB_KEYS = '@D:\Claude\Корзина\дубляж-улучшения\ударения-ключи.txt'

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
    Set-Shkala @{ percent = 98; detail = 'прослушка было/стало/оригинал' }
    & $py $tool --прослушка 2>&1 | ForEach-Object { Say "$_" }
    Set-Shkala @{ percent = 99; detail = 'варианты: 8, 9, 10, Умбра' }
    & $py $tool --варианты 2>&1 | ForEach-Object { $s = "$_"; if ($s -match 'варианты|Error|Traceback') { Say $s } }
}
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })
