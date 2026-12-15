param([int]$Part = 1, [int]$Parts = 2, [string]$Extra = '')
# Одна копия исправителя: прогоны по 200 реплик, каждый с чистой памятью
# (19.11.2026 три копии без перезапусков исчерпали оперативную память).
$env:PYTHONUTF8 = '1'
$env:PYTHONWARNINGS = 'ignore'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false   # иначе вывод python не распознаётся (19.11.2026)
$root = Split-Path $PSScriptRoot
$log = "$env:TEMP\cd-voice-tmp\fix$Part.log"
for ($k = 0; $k -lt 40; $k++) {
    $out = & "$root\.venv-gpu\Scripts\python.exe" "$PSScriptRoot\исправить.py" --доля "$Part/$Parts" --N 200 $Extra 2>$null
    $out | Out-File $log -Append -Encoding utf8
    if (($out -join ' ') -match 'исправить: 0' -or $LASTEXITCODE -ne 0 -and $k -gt 5) { break }
}
