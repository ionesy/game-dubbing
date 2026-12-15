# Дополнение для DMM: женский Клифф и Оонгка, 10.12.2026 (собрано из dmm.ps1).
# дубляж\в_dmm_женский.py: готовые High из установщик\data + перекодировка ужатых в High 48 → DMM\Russian Voice-Over (AI) - DMM.zip
# Файлы игры не трогает (только читает 0.pamt). Окно скрыто, ход — на шкале, журнал — дубляж-готово\dmm-женский.log.
$r = "D:\Дубляж\Crimson Desert"
$py = "$r\.venv-gpu\Scripts\python.exe"
. "$PSScriptRoot\shkala.ps1"
$status = "$PSScriptRoot\zhenskiy-dmm.status.json"
$stopf = "$r\дубляж-готово\СТОП-dmm-женский"
$log = "$r\дубляж-готово\dmm-женский.log"
$env:PYTHONUTF8 = '1'; $env:PYTHONWARNINGS = 'ignore'; $env:PYTHONUNBUFFERED = '1'
Remove-Item Env:DUB_PACK, Env:DUB_KEYS, Env:DUB_DONE, Env:DUB_LIMIT -ErrorAction SilentlyContinue
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Say([string]$s) { Add-Content -Path $log -Value ((Get-Date -Format 'dd.MM HH:mm:ss ') + $s) -Encoding UTF8 }
Remove-Item $stopf -ErrorAction SilentlyContinue
Start-Shkala -File $status -Title 'Женский Клифф и Оонгка — пакет для DMM' -StopFile $stopf
Say '=== старт'
Set-Shkala @{ state = 'running'; percent = 0; detail = 'готовлю список реплик' }
$p = Start-Process -FilePath $py -ArgumentList ('"' + "$r\дубляж\в_dmm_женский.py" + '"') -NoNewWindow -PassThru `
    -RedirectStandardOutput "$r\дубляж-готово\dmm-женский.out.txt" -RedirectStandardError "$r\дубляж-готово\dmm-женский.err.txt"
$null = $p.Handle   # без этого ExitCode у Start-Process -PassThru пустой (08.12.2026)
$seen = 0
while (-not $p.HasExited) {
    Start-Sleep 3
    if (Test-Path $stopf) { Stop-Process -Id $p.Id -Force; Get-Process WwiseConsole -ErrorAction SilentlyContinue | Stop-Process -Force; break }
    $lines = @(Get-Content "$r\дубляж-готово\dmm-женский.out.txt" -Encoding UTF8 -ErrorAction SilentlyContinue)
    for ($k = $seen; $k -lt $lines.Count; $k++) {
        $s = $lines[$k]
        if ($s -match '^ШКАЛА ([\d.]+)\|([^|]*)\|(.*)$') {
            Set-Shkala @{ state = 'running'; percent = [double]$matches[1]; detail = $matches[2]; eta = $matches[3] }
        } elseif ($s.Trim()) { Say $s }
    }
    $seen = $lines.Count
}
$p.WaitForExit()
$lines = @(Get-Content "$r\дубляж-готово\dmm-женский.out.txt" -Encoding UTF8 -ErrorAction SilentlyContinue)
for ($k = $seen; $k -lt $lines.Count; $k++) { if ($lines[$k] -notmatch '^ШКАЛА' -and $lines[$k].Trim()) { Say $lines[$k] } }
Get-Content "$r\дубляж-готово\dmm-женский.err.txt" -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_.Trim() } | ForEach-Object { Say ('ERR ' + $_) }
$end = $(if (Test-Path $stopf) { 'stopped' } elseif ($p.ExitCode -eq 0) { 'done' } else { 'error' })
Say ('=== конец: ' + $end + ' (код ' + $p.ExitCode + ')')
Stop-Shkala $end -Note $(if ($end -eq 'error') { 'смотри дубляж-готово\dmm-женский.log' } else { '' })
