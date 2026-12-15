# После правок (udareniya-golos) — остаток английского начала (приостановлено 12.12 22:52, чтобы показать реплику 06).
$j = $PSScriptRoot
Start-Sleep 30
while ((Get-Content "$j\udareniya-golos.status.json" -Raw -Encoding UTF8 | ConvertFrom-Json).state -eq 'running') { Start-Sleep 60 }
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-Command','Start-Sleep 8; & ''D:\Claude\Шкала процессов\открыть.ps1'' -Status ''D:\Дубляж\Crimson Desert\jobs\angl-nachalo.status.json'''
& "$j\modeli.ps1" -Name 'angl-nachalo' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Английское начало — остаток' -ScriptArgs 'дубляж-готово\англ-начало-озвучка.tsv D:\Claude\Корзина\англ-начало-озвучка'
