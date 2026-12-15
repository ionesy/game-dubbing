# Собрать установщик-мастер: установщик\Russian Voice-Over Installer.exe (03.12.2026; до 10.12 — «Установить русскую озвучку.exe»).
# Компилятор — csc из .NET Framework 4 (есть в каждой Windows 10/11), C# 5.
# Данные (manifest/data/version) — в установщик\data\, их выгружает дубляж\в_игру.py --выгрузить "установщик\data".
$src = $PSScriptRoot
$out = Join-Path (Split-Path $src) 'установщик\Russian Voice-Over Installer.exe'
$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:winexe /codepage:65001 /optimize+ /out:$out "/win32manifest:$src\app.manifest" "/win32icon:$src\icon.ico" `
    /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Core.dll "$src\Program.cs"
if ($LASTEXITCODE -eq 0) { Write-Host ('собрано: ' + $out) } else { Write-Host 'ошибка сборки' }
