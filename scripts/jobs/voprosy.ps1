# Вопросительная интонация (03.12.2026, Anatoly: «А — как оригинал»). Оценка мелодии всех вопросов →
# выбор (разметка изменилась или мелодия < 0.4) → ждёт конца «ударения 2» → переозвучка (генератор: для вопросов
# несколько дублей, мелодия ближе к оригиналу) → прослушка «Вопросы». В игру не пишет.
# Остановить: «Стоп» на шкале или закрыть окно. Запустить снова — готовое пропускается.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$tool = "$r\дубляж\улучшения\вопросы.py"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\voprosy.status.json"
$stop = "$r\дубляж-готово\СТОП"
$stopq = "$r\дубляж-готово\СТОП-вопросы"   # своя кнопка «Стоп»: общий СТОП остановил бы и «ударения 2»
$prog = "$r\дубляж-готово\прогресс.txt"
$log = "$r\дубляж-готово\вопросы.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.8'   # 80% — просьба Anatoly 05.12.2026
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Дубляж — вопросы'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function Say([string]$s) { Write-Host $s; Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm ') + $s) -Encoding UTF8 }

Start-Shkala -File $status -Title 'Дубляж — вопросы' -StopFile $stopq
Remove-Item $stopq -ErrorAction SilentlyContinue
$env:PYTHONUNBUFFERED = '1'
Say '=== старт'
if (-not (Test-Path "$r\дубляж-готово\вопросы-оценка.tsv")) {
    Set-Shkala @{ state = 'running'; note = ''; percent = 0; detail = 'оцениваю мелодию вопросов' }
    & $py $tool --оценить 2>&1 | ForEach-Object {
        $s = "$_"
        if ($s -match 'ХОД (\d+)/(\d+)') {
            Set-Shkala @{ state = 'running'; percent = [math]::Round(20 * [double]$matches[1] / [double]$matches[2], 1); detail = ('оценка мелодии: {0} из {1}' -f $matches[1], $matches[2]) }
        } elseif ($s -match 'вопросов|оценено|Error|Traceback') { Say $s }
    }
}
& $py $tool --выбрать 0.4 2>&1 | ForEach-Object { Say "$_" }
$st2 = "$PSScriptRoot\udareniya2.status.json"
while ((Test-Path $st2) -and ((Get-Content $st2 -Raw -Encoding UTF8) -match '"state":"(running|paused)"')) {
    if (Test-Path $stopq) { break }
    Set-Shkala @{ state = 'paused'; percent = 20; note = 'жду конца «ударения 2»'; detail = 'ждёт: сначала заканчивается переозвучка ударений' }
    Start-Sleep 60
}
if (Test-Path $stopq) { Remove-Item $stopq; Say '=== конец: stopped'; Stop-Shkala stopped; exit }
Set-Shkala @{ state = 'running'; note = ''; detail = 'убираю прежние версии' }
if (-not (Test-Path "D:\Claude\Корзина\дубляж-улучшения\вопросы-ключи.txt")) {
    & $py $tool --убрать 2>&1 | ForEach-Object { Say "$_" }
}
$env:DUB_KEYS = '@D:\Claude\Корзина\дубляж-улучшения\вопросы-ключи.txt'

$end = 'done'
$i = 0
foreach ($pack in @('', 'dlc')) {
    $i++
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    $fails = 0
    Say ('=== ' + $name)
    do {
        & $py "$r\дубляж\генератор.py" 2>&1 | ForEach-Object {
            $s = "$_"
            if ((Test-Path $stopq) -and -not (Test-Path $stop)) { New-Item -ItemType File $stop | Out-Null }
            if ($s -match '^\s*([\d.]+)%') {
                $pc = [double]::Parse($matches[1], $inv)
                $detail = $name; $eta = ''
                if (Test-Path $prog) {
                    $t = Get-Content $prog -Raw -Encoding UTF8
                    if ($t -match 'Готово (\d+) из (\d+)') { $detail = ('{0}: {1} из {2}' -f $name, $matches[1], $matches[2]) }
                    if ($t -match 'примерно (\d+) мин') { $eta = Format-ShkalaEta ([double]$matches[1]) }
                }
                Set-Shkala @{ state = 'running'; note = ''; percent = [math]::Round(20 + ($i - 1) * 39 + $pc * 0.39, 1); detail = $detail; eta = $eta }
            } elseif ($s -match 'пауза') { Set-Shkala @{ state = 'paused'; note = 'запущена игра' } }
            elseif ($s -match 'продолжаю') { Set-Shkala @{ state = 'running'; note = '' } }
            if ($s -match 'реплик \d+|готово|пауза|остановлено|перезапуск|ошибка|Error|Traceback') { Say $s }
        }
        $code = $LASTEXITCODE
        if ($code -eq 3) { Say '--- перезапуск с чистой памятью ---'; Start-Sleep 5 }
        elseif ($code -ne 0 -and -not (Test-Path $stop) -and $fails -lt 3) {   # сбой драйвера видеокарты 06.12.2026 — не стоять полдня
            $fails++; Say ("--- сбой (код $code), повтор $fails из 3 через 2 мин ---"); Start-Sleep 120; $code = 3 }
    } while ($code -eq 3)
    if ((Test-Path $stop) -or ((Get-Content "$r\дубляж-готово\журнал.txt" -Tail 1 -Encoding UTF8) -match 'остановлено')) { $end = 'stopped'; break }
    if ($code -ne 0) { $end = 'error'; break }
}
if ($end -eq 'done') {
    Set-Shkala @{ percent = 99; detail = 'прослушка было/стало/оригинал'; eta = '' }
    & $py $tool --прослушка 2>&1 | ForEach-Object { Say "$_" }
}
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })

