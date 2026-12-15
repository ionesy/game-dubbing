# Ночные улучшения дубляжа (03.12.2026, Anatoly: «запусти все процессы по очереди, а я пока посплю»).
# По очереди: 1) Machine Mantis + реплики, не влезшие в игру; 2) сверка звука с субтитрами (вся игра);
# 3) замер живости интонации; 4) переделка самых «ровных» реплик.
# (Папки для прослушки — ударения, женские голоса, короткие высокие — собраны заранее.)
# В игру НЕ пишет — установка утром после «да» Anatoly.
# Запускать отдельным окном PowerShell (Wwise из вкладки Terminal не видит проект). Закрыть окно = остановить.
# «Стоп» на шкале — мягкая остановка (файл дубляж-готово\СТОП-улучшения). Повторный запуск продолжает.
# Пока запущена игра — пауза. Нагрузка видеокарты ~70%.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
$u = "$r\дубляж\улучшения"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\nochnye-uluchsheniya.status.json"
$stop = "$r\дубляж-готово\СТОП-улучшения"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:TRANSFORMERS_VERBOSITY = 'error'; $env:HF_HUB_OFFLINE = '1'
$env:DUB_LOAD = '0.7'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$host.UI.RawUI.WindowTitle = 'Дубляж — ночные улучшения'
$log = "$r\дубляж-готово\ночные-улучшения.log"
if (Test-Path $stop) { Remove-Item $stop }

$steps = @(
    @{ n = 1; title = 'Mantis и не влезшие реплики'; args = @("$u\короткие_и_mantis.py") },
    @{ n = 2; title = 'Сверка звука с субтитрами'; args = @("$u\звук_субтитры.py") },
    @{ n = 3; title = 'Замер живости интонации'; args = @("$u\живость.py", '--скан') },
    @{ n = 4; title = 'Переделка «ровных» реплик'; args = @("$u\живость.py", '--переделать', '600') }
)
Start-Shkala -File $status -Title 'Дубляж — ночные улучшения' -StopFile $stop
$end = 'done'
foreach ($s in $steps) {
    if (Test-Path $stop) { $end = 'stopped'; break }
    $head = ('Шаг {0} из 4: {1}' -f $s.n, $s.title)
    Write-Host ('=== ' + $head)
    Add-Content -Path $log -Value ('=== ' + (Get-Date -Format 'dd.MM HH:mm') + ' ' + $head) -Encoding UTF8
    Set-Shkala @{ state = 'running'; percent = (($s.n - 1) * 25); detail = $head; eta = '' }
    & $py @($s.args) 2>&1 | ForEach-Object {
        $line = "$_"
        if ($line -match '^ХОД (\d+)/(\d+) ?(.*)$') {
            $pc = [math]::Round(($s.n - 1) * 25 + 25 * [double]$matches[1] / [math]::Max(1, [double]$matches[2]), 1)
            Set-Shkala @{ state = 'running'; note = ''; percent = $pc; detail = ('{0}: {1} из {2}' -f $head, $matches[1], $matches[2]) }
        } elseif ($line -match '^ПАУЗА') {
            Set-Shkala @{ state = 'paused'; note = 'запущена игра' }
        } else {
            Write-Host $line
            Add-Content -Path $log -Value $line -Encoding UTF8
        }
    }
    if ($LASTEXITCODE -ne 0) { Add-Content -Path $log -Value ('!!! шаг ' + $s.n + ' упал, код ' + $LASTEXITCODE) -Encoding UTF8 }
}
if (Test-Path $stop) { $end = 'stopped' }
Stop-Shkala $end
Add-Content -Path $log -Value ('=== ' + (Get-Date -Format 'dd.MM HH:mm') + ' конец: ' + $end) -Encoding UTF8
Write-Host '=== Готово. Журнал — дубляж-готово\ночные-улучшения.log. Окно можно закрыть.'
