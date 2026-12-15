# Шкала процессов — функции для долгой задачи (28.11.2026).
# Копию класть в <проект>\jobs\shkala.ps1 (вкладка Terminal не видит файлов вне папок сессии) и подключать:
#   . "$PSScriptRoot\shkala.ps1"
#   Start-Shkala -File "$PSScriptRoot\<имя>.status.json" -Title 'Что делаем' [-StopFile '<файл мягкой остановки>']
#   Set-Shkala @{ percent = 12.5; detail = 'что сейчас'; eta = '~2 ч' }      # state: running | paused (+ note)
#   Stop-Shkala done | stopped | error
# Окно показывает Claude: & "D:\Claude\Шкала процессов\открыть.ps1" -Status <тот же .status.json>
$global:ShkalaFile = $null
$global:ShkalaState = @{}

function Write-ShkalaFile {
    $global:ShkalaState.updated = (Get-Date).ToString('o')
    $json = $global:ShkalaState | ConvertTo-Json -Compress
    $enc = New-Object System.Text.UTF8Encoding $false
    $tmp = $global:ShkalaFile + '.tmp'
    try {
        [System.IO.File]::WriteAllText($tmp, $json, $enc)
        Move-Item -LiteralPath $tmp -Destination $global:ShkalaFile -Force -ErrorAction Stop
    } catch {
        try { [System.IO.File]::WriteAllText($global:ShkalaFile, $json, $enc) } catch {}
    }
}

function Start-Shkala {
    param([Parameter(Mandatory)] [string]$File, [Parameter(Mandatory)] [string]$Title, [string]$StopFile = '')
    $global:ShkalaFile = $File
    $global:ShkalaState = @{ title = $Title; percent = 0; detail = ''; eta = ''; state = 'running'; note = ''; pid = $PID }
    if ($StopFile) { $global:ShkalaState.stop_file = $StopFile }
    Write-ShkalaFile
}

function Set-Shkala {
    param([Parameter(Mandatory)] [hashtable]$Values)
    if (-not $global:ShkalaFile) { return }
    foreach ($k in $Values.Keys) { $global:ShkalaState[$k] = $Values[$k] }
    Write-ShkalaFile
}

function Stop-Shkala {
    param([ValidateSet('done', 'stopped', 'error')] [string]$State = 'done', [string]$Note = '')
    if (-not $global:ShkalaFile) { return }
    $global:ShkalaState.state = $State
    if ($State -eq 'done') { $global:ShkalaState.percent = 100; $global:ShkalaState.eta = '' }
    if ($Note) { $global:ShkalaState.note = $Note }
    Write-ShkalaFile
}

# Минуты — в «~2 ч 10 мин»
function Format-ShkalaEta([double]$Min) {
    if ($Min -lt 1) { return 'меньше минуты' }
    if ($Min -lt 60) { return ('~{0} мин' -f [math]::Round($Min)) }
    $h = [math]::Floor($Min / 60); $m = [math]::Round($Min - $h * 60)
    if ($h -ge 10 -or $m -eq 0) { return ('~{0} ч' -f [math]::Round($Min / 60)) }
    return ('~{0} ч {1} мин' -f $h, $m)
}
