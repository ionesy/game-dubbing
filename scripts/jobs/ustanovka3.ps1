# Установка новой озвучки в игру + установщик + архив (08.12.2026, Anatoly: «Да, ставь» — после «ударения 2» и «вопросов»).
# 1) в_игру.py --выгрузить установщик\data --и-в-игру — основная игра, потом DLC (пишет в архивы игры на месте)
# 2) установщик_дособрать.py — 92 реплики DLC без копии английского оригинала → в установщик
# 3) архив_раздачи.py — «Crimson Desert - русская озвучка.zip»
# Окно скрыто, ход — на шкале, журнал — дубляж-готово\установка-0812.log. Игра запущена — ждёт, пока закроют.
# «Стоп» на шкале срабатывает между шагами (запись в архивы игры не прерывается на середине).
# Откат игры — Steam → Проверить целостность файлов.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\ustanovka3.status.json"
$stopf = "$r\дубляж-готово\СТОП-установка"
$log = "$r\дубляж-готово\установка-0812.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:PYTHONUNBUFFERED = '1'
Remove-Item Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Remove-Item $stopf -ErrorAction SilentlyContinue
Start-Shkala -File $status -Title 'Дубляж — установка в игру' -StopFile $stopf
Say '=== старт'
while (Get-Process | Where-Object { $_.ProcessName -match 'CrimsonDesert' }) {
    if (Test-Path $stopf) { break }
    Set-Shkala @{ state = 'paused'; note = 'закрой Crimson Desert'; detail = 'жду, пока игра закроется' }
    Start-Sleep 20
}
$end = 'done'
$i = 0
foreach ($pack in @('', 'dlc')) {
    if (Test-Path $stopf) { $end = 'stopped'; break }
    $i++
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    Say ('=== ' + $name)
    $base = $(if ($pack) { 80 } else { 0 })
    $span = $(if ($pack) { 12 } else { 80 })
    Set-Shkala @{ state = 'running'; note = ''; percent = $base; detail = ($name + ': готовлю список') }
    & $py "$r\дубляж\в_игру.py" --выгрузить "$r\установщик\data" --и-в-игру 2>&1 | ForEach-Object {
        $s = "$_"
        if ($s -match 'преобразовано (\d+) / (\d+), [\d.]+ с/шт, осталось ~(\d+) мин') {
            $pc = [math]::Round($base + $span * 0.95 * [double]$matches[1] / [double]$matches[2], 1)
            Set-Shkala @{ state = 'running'; percent = $pc; detail = ('{0}: {1} из {2}' -f $name, $matches[1], $matches[2]); eta = (Format-ShkalaEta ([double]$matches[3])) }
        } else {
            Say $s
            if ($s -match 'выгружено') { Set-Shkala @{ detail = ($name + ': установщик собран, пишу в игру'); eta = '' } }
            elseif ($s -match 'записано в') { Set-Shkala @{ detail = ($name + ': записываю в архивы игры'); eta = '' } }
        }
    }
    if ($LASTEXITCODE -ne 0) { Say "в_игру.py: код $LASTEXITCODE"; $end = 'error'; break }
}
if ($end -eq 'done' -and -not (Test-Path $stopf)) {
    Set-Shkala @{ percent = 92; detail = 'дособираю DLC в установщик'; eta = '' }
    & $py "$r\дубляж\установщик_дособрать.py" 2>&1 | ForEach-Object { Say "$_" }
    if ($LASTEXITCODE -ne 0) { Say "дособрать: код $LASTEXITCODE"; $end = 'error' }
}
if ($end -eq 'done' -and -not (Test-Path $stopf)) {
    Set-Shkala @{ percent = 94; detail = 'упаковываю архив для раздачи'; eta = '~10 мин' }
    & $py "$r\дубляж\архив_раздачи.py" 2>&1 | ForEach-Object {
        $s = "$_"
        if ($s -match 'АРХИВ (\d+)/(\d+)') { Set-Shkala @{ percent = [math]::Round(94 + 5 * [double]$matches[1] / [double]$matches[2], 1); detail = 'архив: файл ' + $matches[1] + ' из ' + $matches[2] } }
        else { Say $s }
    }
    if ($LASTEXITCODE -ne 0) { Say "архив: код $LASTEXITCODE"; $end = 'error' }
}
if ($end -eq 'done' -and (Test-Path $stopf)) { $end = 'stopped' }
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })