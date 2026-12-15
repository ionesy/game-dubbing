# Проверка всего дубляжа (02.12.2026, просьба Anatoly): распознавание речи по всем готовым репликам —
# обрыв, съеденный конец, чужой текст, английское начало. Основная игра, потом DLC.
# Только читает и пишет отчёты: дубляж-готово\проверка-англ-1.tsv (игра), проверка-англ-dlc-1.tsv (DLC).
# Ничего не переозвучивает и в игру не пишет. Исправление — отдельно, после разбора отчёта.
# Стоп: кнопка «Стоп» на шкале (файл дубляж-готово\СТОП-проверка), Ctrl+C или закрыть вкладку.
# Продолжить — запустить снова: проверенное пропускается (*.сделано).
# Запущена игра — пауза. Нагрузка видеокарты ~70% (DUB_LOAD=0.7), короткие порции.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\proverka.status.json"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'; $env:DUB_BATCH = '6'; $env:OMP_NUM_THREADS = '6'; $env:MKL_NUM_THREADS = '6'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$inv = [System.Globalization.CultureInfo]::InvariantCulture

$end = 'done'
foreach ($pack in @('', 'dlc')) {
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    Write-Host ('=== ' + $name)
    Start-Shkala -File $status -Title ('Проверка дубляжа, ' + $name) -StopFile "$r\дубляж-готово\СТОП-проверка"
    Set-Shkala @{ state = 'running'; percent = 0; detail = 'загружаю распознавание речи' }
    do {
        & $py "$r\дубляж\проверка_англ.py" --полная --продолжить --доля 1/1 2>$null | ForEach-Object {
            $s = "$_"
            Write-Host $s
            if ($s -match '^(\d+) из (\d+) \((\d+)%\), плохих (\d+), осталось ~(\d+) мин') {
                Set-Shkala @{ state = 'running'; note = ''; percent = [double]$matches[3];
                    detail = ('{0} из {1} · плохих {2}' -f $matches[1], $matches[2], $matches[4]);
                    eta = (Format-ShkalaEta ([double]$matches[5])) }
            } elseif ($s -match '^проверить: (\d+)') {
                Set-Shkala @{ state = 'running'; note = ''; detail = ('осталось проверить {0}' -f $matches[1]) }
            }
        }
        $code = $LASTEXITCODE
        if ($code -eq 3) {
            Set-Shkala @{ state = 'paused'; note = 'запущена игра' }
            while (Get-Process | Where-Object { $_.ProcessName -match 'CrimsonDesert' }) { Start-Sleep 30 }
        }
    } while ($code -eq 3)
    if ($code -eq 4) { $end = 'stopped'; break }
    if ($code -ne 0) { $end = 'error'; break }
}
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри вкладку' } else { '' })
Write-Host '=== Проверка закончилась. Отчёты — дубляж-готово\проверка-англ-1.tsv и проверка-англ-dlc-1.tsv. Вкладку можно закрыть.'
