# Пересборка данных exe-установщика под новую версию игры (патч 10.12.2026 10:38), Anatoly: «Давай переделаем установщик… все 100%».
# дубляж\в_игру.py --проба --выгрузить установщик\data-новая: игра, потом DLC. В игру НЕ пишет (--проба), только читает 0.pamt/.paz.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\ustanovshik-novaya.status.json"
$stopf = "$r\дубляж-готово\СТОП-установщик"
$log = "$r\дубляж-готово\установщик-новая.log"
$out = "$r\установщик\data-новая"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:PYTHONUNBUFFERED = '1'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Remove-Item $stopf -ErrorAction SilentlyContinue
Start-Shkala -File $status -Title 'Установщик под новую версию игры' -StopFile $stopf
Say '=== старт'
$end = 'done'
foreach ($pack in @(@{ tag = ''; name = 'игра'; base = 0; span = 85 }, @{ tag = 'dlc'; name = 'DLC'; base = 85; span = 15 })) {
    if ($pack.tag) { $env:DUB_PACK = $pack.tag } else { Remove-Item Env:DUB_PACK -ErrorAction SilentlyContinue }
    Say ('--- ' + $pack.name)
    Set-Shkala @{ state = 'running'; percent = $pack.base; detail = ($pack.name + ': готовлю список') }
    $o = "$r\дубляж-готово\установщик-новая.out.txt"; $e = "$r\дубляж-готово\установщик-новая.err.txt"
    $p = Start-Process -FilePath $py -ArgumentList ('"' + "$r\дубляж\в_игру.py" + '" --проба --выгрузить "' + $out + '"') -NoNewWindow -PassThru -RedirectStandardOutput $o -RedirectStandardError $e
    $null = $p.Handle
    $seen = 0
    while (-not $p.HasExited) {
        Start-Sleep 3
        if (Test-Path $stopf) { Stop-Process -Id $p.Id -Force; Get-Process WwiseConsole -ErrorAction SilentlyContinue | Stop-Process -Force; break }
        $lines = @(Get-Content $o -Encoding UTF8 -ErrorAction SilentlyContinue)
        for ($k = $seen; $k -lt $lines.Count; $k++) {
            $s = $lines[$k]
            if ($s -match 'преобразовано (\d+) / (\d+).*осталось ~(\d+) мин') {
                $pc = $pack.base + $pack.span * [double]$matches[1] / [double]$matches[2]
                Set-Shkala @{ state = 'running'; percent = $pc; detail = ($pack.name + ': ' + $matches[1] + ' из ' + $matches[2]); eta = (Format-ShkalaEta ([double]$matches[3])) }
            } elseif ($s.Trim()) { Say $s }
        }
        $seen = $lines.Count
    }
    $p.WaitForExit()
    $lines = @(Get-Content $o -Encoding UTF8 -ErrorAction SilentlyContinue)
    for ($k = $seen; $k -lt $lines.Count; $k++) { if ($lines[$k] -notmatch 'преобразовано' -and $lines[$k].Trim()) { Say $lines[$k] } }
    Get-Content $e -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_.Trim() } | Select-Object -Last 20 | ForEach-Object { Say ('ERR ' + $_) }
    if (Test-Path $stopf) { $end = 'stopped'; break }
    if ($p.ExitCode -ne 0) { $end = 'error'; break }
}
Say ('=== конец: ' + $end)
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри дубляж-готово\установщик-новая.log' } else { '' })
