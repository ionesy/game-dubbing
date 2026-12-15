# Продолжить переозвучку «ударения 2» и «вопросы» после паузы (03.12.2026). Готовое пропускается.
# Окна консоли скрыты, ход — на шкале «Процессы» (две полосы), «Стоп» — на ней.
# Запуск через Win32_Process.Create (04.12.2026): процессы, запущенные из сессии Claude, приложение закрывает
# вместе с собой при перезапуске (ночью 04.12 в 02:17 задачи пропали) — так они от приложения не зависят.
$j = $PSScriptRoot
$root = Split-Path $j
Remove-Item "$root\дубляж-готово\СТОП", "$root\дубляж-готово\СТОП-вопросы" -ErrorAction SilentlyContinue
$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
foreach ($n in 'udareniya2', 'voprosy') {
    $cmd = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + "$j\$n.ps1" + '"'
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $root; ProcessStartupInformation = $si }
    Write-Host ("{0}: код {1}, pid {2}" -f $n, $r.ReturnValue, $r.ProcessId)
    Start-Sleep 3
    & "D:\Claude\Шкала процессов\открыть.ps1" -Status "$j\$n.status.json"
}
