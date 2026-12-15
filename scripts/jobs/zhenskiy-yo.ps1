# Две реплики женского Клиффа с правками «ё» (моём, чё), 10.12.2026; ключи — zhenskiy-yo.keys.txt.
# Женская версия Клиффа и Оонгки (голос Дамиан) — 10.12.2026, Anatoly выбрал вариант A пробы.
# Только реплики unique_kliff и unique_oongka, текст в женском роде, итог — дубляж-женский\<голос>\<ключ>.ogg.
# Основной дубляж (дубляж-готово) не трогает. Пока запущена игра — пауза. «Стоп» — на шкале. Продолжить — запустить снова.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\zhenskiy-yo.status.json"
$outdir = "$r\дубляж-женский"
$prog = "$outdir\прогресс.txt"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'
Remove-Item Env:DUB_PACK, Env:DUB_LIMIT -ErrorAction SilentlyContinue; $env:DUB_KEYS = '@' + "$PSScriptRoot\zhenskiy-yo.keys.txt"
$env:DUB_DONE = $outdir; $env:DUB_VOICES = 'unique_kliff,unique_oongka'; $env:DUB_FEMALE_DONOR = 'голос:unique_damian'
New-Item -ItemType Directory -Force $outdir | Out-Null
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture

# Строка генератора → шкала
function Update-DubBar([string]$s) {
    if ($s -match '^\s*([\d.]+)%\s+[\d.]+ ГБ\s+(\S+)') {
        $pc = [double]::Parse($matches[1], $inv); $voice = $matches[2]
        $detail = $voice; $eta = ''
        if (Test-Path $prog) {
            $t = Get-Content $prog -Raw -Encoding UTF8
            if ($t -match 'Готово (\d+) из (\d+)') { $detail = ('{0} из {1} · {2}' -f $matches[1], $matches[2], $voice) }
            if ($t -match 'примерно (\d+) мин') { $eta = Format-ShkalaEta ([double]$matches[1]) }
        }
        Set-Shkala @{ state = 'running'; note = ''; percent = $pc; detail = $detail; eta = $eta }
    } elseif ($s -match 'реплик (\d+), готово (\d+)') {
        $total = [double]$matches[1]; $done = [double]$matches[2]
        $pc = 0; if ($total) { $pc = [math]::Round(100 * $done / $total, 1) }
        Set-Shkala @{ state = 'running'; note = ''; percent = $pc; detail = ('{0} из {1} · загружаю модели' -f $done, $total) }
    } elseif ($s -match 'пауза') {
        Set-Shkala @{ state = 'paused'; note = 'запущена игра' }
    } elseif ($s -match 'продолжаю') {
        Set-Shkala @{ state = 'running'; note = '' }
    } elseif ($s -match 'перезапуск') {
        Set-Shkala @{ detail = 'перезапуск с чистой памятью' }
    }
}

$end = 'done'
foreach ($pack in @('', 'dlc')) {
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    Write-Host ('=== ' + $name)
    Start-Shkala -File $status -Title ('Женский Клифф — правки ё, ' + $name) -StopFile "$outdir\СТОП"
    do {
        & $py "$r\дубляж\генератор.py" 2>&1 | ForEach-Object {
            $s = "$_"
            if ($s -match '^\s*\d+\.\d%|старт|готово|пауза|продолжаю|остановлено|перезапуск|ошибка|Error|Traceback') {
                Write-Host $s
                Update-DubBar $s
            }
        }
        $code = $LASTEXITCODE
        if ($code -eq 3) { Write-Host '--- перезапуск с чистой памятью ---'; Start-Sleep 5 }
    } while ($code -eq 3)
    if ((Test-Path "$outdir\СТОП") -or
        ((Get-Content "$outdir\журнал.txt" -Tail 1 -Encoding UTF8) -match 'остановлено')) { $end = 'stopped'; break }
    if ($code -ne 0) { $end = 'error'; break }
}
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри журнал' } else { '' })
Write-Host '=== Генератор остановился. Журнал — дубляж-женский\журнал.txt. Вкладку можно закрыть.'
