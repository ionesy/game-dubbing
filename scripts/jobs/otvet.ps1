# Ответ Anatoly на прослушки (03.12.2026): «темп» → «тэмп» (42), нищенка nhw_child_beggar_2 — детский голос (54),
# потом лучший дубль для Марселлы («металл») и Oongka «Понятно.» (съеден конец), прослушка «Ответ — правки».
# В игру не пишет. Остановить: «Стоп» на шкале или закрыть окно. Запустить снова — готовое пропускается.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$tool = "$r\дубляж\улучшения\ответ_прослушки.py"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\otvet.status.json"
$stop = "$r\дубляж-готово\СТОП"
$prog = "$r\дубляж-готово\прогресс.txt"
$log = "$r\дубляж-готово\ответ-0312.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Дубляж — ответ на прослушки'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function Say([string]$s) { Write-Host $s; Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm ') + $s) -Encoding UTF8 }

Start-Shkala -File $status -Title 'Дубляж — ответ на прослушки' -StopFile $stop
Say '=== старт'
Set-Shkala @{ state = 'running'; note = ''; percent = 0; detail = 'переозвучка: тэмп и детский голос' }
$env:DUB_KEYS = '@D:\Claude\Корзина\дубляж-улучшения\ответ-0312-ключи.txt'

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
    Set-Shkala @{ percent = 97; detail = 'Марселла и «Понятно»: лучший дубль'; eta = '' }
    & $py $tool --лучшие 2>&1 | ForEach-Object { $s = "$_"; if ($s -match 'лучшие|sig|лучше|Error|Traceback') { Say $s } }
    Set-Shkala @{ percent = 99; detail = 'прослушка' }
    & $py $tool --прослушка 2>&1 | ForEach-Object { Say "$_" }
}
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })
