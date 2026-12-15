# Проба новых моделей озвучки (12.12.2026): шаг 1 — скачать VoxCPM2 и CosyVoice3 (дубляж\скачать_модели.py).
# Файлы игры не трогает. Окно скрыто, ход — на шкале, журнал — дубляж-готово\модели.log.
param([string]$Script = 'скачать_модели.py', [string]$Venv = '.venv-cosyvoice', [string]$Title = 'Новые модели — скачивание',
      [string]$Name = 'modeli', [string]$ScriptArgs = '')
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\$Venv\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\$Name.status.json"
$stopf = "$r\дубляж-готово\СТОП-$Name"
$log = "$r\дубляж-готово\$Name.log"
$out = "$r\дубляж-готово\$Name.out.txt"
$err = "$r\дубляж-готово\$Name.err.txt"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:PYTHONUNBUFFERED = '1'; $env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Remove-Item $stopf -ErrorAction SilentlyContinue
Start-Shkala -File $status -Title $Title -StopFile $stopf
Say ('=== старт ' + $Script + ' ' + $ScriptArgs)
Set-Shkala @{ state = 'running'; percent = 0; detail = 'запуск' }
$a = '"' + "$r\дубляж\$Script" + '"'
if ($ScriptArgs) { $a += ' ' + $ScriptArgs }
$p = Start-Process -FilePath $py -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
$null = $p.Handle
$seen = 0
while (-not $p.HasExited) {
    Start-Sleep 3
    if (Test-Path $stopf) { Start-Sleep 20; if (-not $p.HasExited) { & taskkill.exe /T /F /PID $p.Id | Out-Null }; break }   # 20 с — скрипт сам заметит стоп; потом всё дерево процессов
    $lines = @(Get-Content $out -Encoding UTF8 -ErrorAction SilentlyContinue)
    for ($k = $seen; $k -lt $lines.Count; $k++) {
        $s = $lines[$k]
        if ($s -match '^ШКАЛА ([\d.]+)\|([^|]*)\|(.*)$') {
            Set-Shkala @{ state = 'running'; percent = [double]$matches[1]; detail = $matches[2]; eta = $matches[3] }
        } elseif ($s.Trim()) { Say $s }
    }
    $seen = $lines.Count
}
$p.WaitForExit()
$lines = @(Get-Content $out -Encoding UTF8 -ErrorAction SilentlyContinue)
for ($k = $seen; $k -lt $lines.Count; $k++) { if ($lines[$k] -notmatch '^ШКАЛА' -and $lines[$k].Trim()) { Say $lines[$k] } }
Get-Content $err -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_.Trim() } | Select-Object -Last 40 | ForEach-Object { Say ('ERR ' + $_) }
$end = $(if (Test-Path $stopf) { 'stopped' } elseif ($p.ExitCode -eq 0) { 'done' } else { 'error' })
Say ('=== конец: ' + $end + ' (код ' + $p.ExitCode + ')')
Stop-Shkala $end -Note $(if ($end -eq 'error') { "смотри дубляж-готово\$Name.log" } else { '' })
