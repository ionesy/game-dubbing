# Проба: синтовые детские голоса, 10.12.2026 (Anatoly: мальчик из видео + поискать такие же).
# дубляж\проба_детских.py → Примеры\Прослушка 10.12\Детские голоса
# В игру не пишет. Окно скрыто, ход — на шкале, журнал — дубляж-готово\detskie.log.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\detskie.status.json"
$stopf = "$r\дубляж-готово\СТОП-детские"
$log = "$r\дубляж-готово\detskie.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:PYTHONUNBUFFERED = '1'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Remove-Item $stopf -ErrorAction SilentlyContinue
Start-Shkala -File $status -Title 'Дубляж — проба: детские голоса' -StopFile $stopf
Say '=== старт'
Set-Shkala @{ state = 'running'; percent = 0; detail = 'загружаю модели' }
$p = Start-Process -FilePath $py -ArgumentList ('"' + "$r\дубляж\проба_детских.py" + '"') -NoNewWindow -PassThru `
    -RedirectStandardOutput "$r\дубляж-готово\detskie.out.txt" -RedirectStandardError "$r\дубляж-готово\detskie.err.txt"
$null = $p.Handle   # без этого ExitCode у Start-Process -PassThru пустой (08.12.2026)
$seen = 0
while (-not $p.HasExited) {
    Start-Sleep 3
    if (Test-Path $stopf) { Stop-Process -Id $p.Id -Force; break }
    $lines = @(Get-Content "$r\дубляж-готово\detskie.out.txt" -Encoding UTF8 -ErrorAction SilentlyContinue)
    for ($k = $seen; $k -lt $lines.Count; $k++) {
        $s = $lines[$k]
        if ($s -match '^ШКАЛА ([\d.]+)\|([^|]*)\|(.*)$') {
            Set-Shkala @{ state = 'running'; percent = [double]$matches[1]; detail = $matches[2]; eta = $matches[3] }
        } elseif ($s.Trim()) { Say $s }
    }
    $seen = $lines.Count
}
$p.WaitForExit()
$lines = @(Get-Content "$r\дубляж-готово\detskie.out.txt" -Encoding UTF8 -ErrorAction SilentlyContinue)
for ($k = $seen; $k -lt $lines.Count; $k++) { if ($lines[$k] -notmatch '^ШКАЛА' -and $lines[$k].Trim()) { Say $lines[$k] } }
Get-Content "$r\дубляж-готово\detskie.err.txt" -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_.Trim() } | ForEach-Object { Say ('ERR ' + $_) }
$end = $(if (Test-Path $stopf) { 'stopped' } elseif ($p.ExitCode -eq 0) { 'done' } else { 'error' })
Say ('=== конец: ' + $end + ' (код ' + $p.ExitCode + ')')
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри дубляж-готово\detskie.log' } else { '' })
