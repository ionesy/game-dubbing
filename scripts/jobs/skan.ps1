# Шкала для сканов ударений (03.12.2026): «все/всё» и «ё» (scan_vse.py), омографы (scan_omo.py).
# Сканы идут в фоне; это окно показывает их ход. «Стоп» на шкале — остановить оба скана.
. "$PSScriptRoot\shkala.ps1"
$tasks = 'C:\Users\anato\AppData\Local\Temp\claude\4e63fa33eb6435d9\a6e28b6f-4cab-4eb2-84cc-c7a6bfc50d10\tasks'
$o1 = "$tasks\b8wxs3jws.output"; $o2 = "$tasks\bs8b7mafu.output"
$stop = 'D:\Дубляж\Crimson Desert\дубляж-готово\СТОП-скан'
$host.UI.RawUI.WindowTitle = 'Дубляж — скан ударений'
Start-Shkala -File "$PSScriptRoot\skan.status.json" -Title 'Дубляж — скан ударений' -StopFile $stop
function Py { @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'scan_(vse|omo)\.py' }) }
while ($true) {
    if (Test-Path $stop) {
        Py | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Remove-Item $stop -ErrorAction SilentlyContinue
        Stop-Shkala stopped; break
    }
    $t1 = if (Test-Path $o1) { Get-Content $o1 -Raw -Encoding UTF8 } else { '' }
    $t2 = if (Test-Path $o2) { Get-Content $o2 -Raw -Encoding UTF8 } else { '' }
    $d1 = $t1 -match 'строк с'
    $d2 = $t2 -match 'готово:'
    $n = 0; $m = [regex]::Matches($t2, 'обработано (\d+)'); if ($m.Count) { $n = [int]$m[$m.Count - 1].Groups[1].Value }
    $pc = [math]::Min(95, [math]::Round(($(if ($d1) { 30 } else { 10 }) + $(if ($d2) { 70 } else { 60 * [math]::Min(1, $n / 30000) })), 0))
    $det = ('все/всё и ё: ' + $(if ($d1) { 'готово' } else { 'идёт' }) + ' · омографы: ' + $(if ($d2) { 'готово' } else { "обработано $n фраз" }))
    if ($d1 -and $d2) { Set-Shkala @{ percent = 100; detail = $det }; Stop-Shkala done; break }
    if (-not (Py).Count -and -not ($d1 -and $d2)) { Set-Shkala @{ detail = $det + ' — скан прервался' }; Stop-Shkala error; break }
    Set-Shkala @{ state = 'running'; percent = $pc; detail = $det; eta = '' }
    Start-Sleep 10
}
