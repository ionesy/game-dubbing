# Запуск jobs\modeli.ps1 скрытым процессом (Win32_Process.Create — не зависит от приложения Claude) + шкала.
# Пример: zapusk.ps1 -Name modeli   |   zapusk.ps1 -Name proba-vox -Script проба_новых.py -Venv .venv-voxcpm -ScriptArgs voxcpm -Title '…'
param([string]$Name = 'modeli', [string]$Script = 'скачать_модели.py', [string]$Venv = '.venv-cosyvoice',
      [string]$Title = 'Новые модели — скачивание', [string]$ScriptArgs = '')
$j = $PSScriptRoot
$root = Split-Path $j
$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$cmd = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + "$j\modeli.ps1" + '" -Name "' + $Name + '" -Script "' + $Script +
       '" -Venv "' + $Venv + '" -Title "' + $Title + '" -ScriptArgs "' + $ScriptArgs + '"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $root; ProcessStartupInformation = $si }
Write-Host ("{0}: код {1}, pid {2}" -f $Name, $r.ReturnValue, $r.ProcessId)
Start-Sleep 3
& "D:\Claude\Шкала процессов\открыть.ps1" -Status "$j\$Name.status.json"
