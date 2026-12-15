# Сборка установщика + установка в игру за одну перекодировку (03.12.2026, Anatoly: «Да, ставь в игру»).
# Установщик для раздачи — установщик\data-*.bin + manifest-*.tsv (в_игру.py --выгрузить ... --и-в-игру).
# Основная игра, потом DLC. Пишет наш звук в архивы 0006 на месте (дубляж\в_игру.py).
# Реплики без нашего .ogg (крики/стоны, «-» в текст-правки) остаются английскими.
# Запускать ОТДЕЛЬНЫМ окном PowerShell, не во вкладке Terminal приложения: оттуда Wwise не видит
# свой проект в AppData\Local (проверено 02.12.2026). Закрыть окно = остановить.
# Игра должна быть закрыта. Откат — Steam → Проверить целостность файлов.
# Остановить: Ctrl+C или закрыть вкладку (до записи в архивы ничего не меняется; запись — в самом конце пакета).
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\ustanovka2.status.json"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$host.UI.RawUI.WindowTitle = 'Дубляж — установка в игру'
if (Get-Process | Where-Object { $_.ProcessName -match 'CrimsonDesert' }) {
    Write-Host 'Игра запущена — закрой Crimson Desert и запусти снова.'; exit
}
$end = 'done'
foreach ($pack in @('', 'dlc')) {
    $env:DUB_PACK = $pack
    $name = $(if ($pack) { 'DLC' } else { 'основная игра' })
    Write-Host ('=== ' + $name)
    Start-Shkala -File $status -Title ('Дубляж — установка в игру, ' + $name)
    Set-Shkala @{ state = 'running'; percent = 0; detail = 'готовлю список' }
    & $py "$r\дубляж\в_игру.py" --выгрузить "$r\установщик\data" --и-в-игру 2>&1 | ForEach-Object {
        $s = "$_"
        Write-Host $s
        if ($_ -is [System.Management.Automation.ErrorRecord]) { Add-Content -Path "$r\дубляж-готово\установка-ошибки.txt" -Value $s -Encoding UTF8 }
        if ($s -match 'преобразовано (\d+) / (\d+), [\d.]+ с/шт, осталось ~(\d+) мин') {
            $pc = [math]::Round(95 * [double]$matches[1] / [double]$matches[2], 1)
            Set-Shkala @{ state = 'running'; percent = $pc; detail = ('{0} из {1}' -f $matches[1], $matches[2]); eta = (Format-ShkalaEta ([double]$matches[3])) }
        } elseif ($s -match 'выгружено') {
            Set-Shkala @{ percent = 96; detail = 'установщик собран, пишу в игру'; eta = '' }
        } elseif ($s -match 'записано в') {
            Set-Shkala @{ percent = 98; detail = 'записываю в архивы игры'; eta = '' }
        } elseif ($s -match 'влезло: (\d+), не влезло') {
            Set-Shkala @{ detail = $s }
        }
    }
    if ($LASTEXITCODE -ne 0) { $end = 'error'; break }
}
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри вкладку' } else { '' })
Write-Host '=== Установка закончилась. Отчёт — дубляж-готово\установка.tsv. Enter — закрыть окно.'
[void][Console]::ReadLine()
