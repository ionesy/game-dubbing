# Досдача ночи 12→13.12: после правок женской версии — недоделанное (генератор выходил по памяти без перезапуска).
$j = $PSScriptRoot
while ($true) {
    $f = "$j\zhenskiy-pravki.status.json"
    if (Test-Path $f) { $st = (Get-Content $f -Raw -Encoding UTF8 | ConvertFrom-Json).state; if ($st -ne 'running') { break } }
    Start-Sleep 60
}
& "$j\modeli.ps1" -Name 'angl-nachalo' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Английское начало — досдача' -ScriptArgs 'дубляж-готово\англ-начало-озвучка.tsv D:\Claude\Корзина\англ-начало-озвучка'
& "$j\modeli.ps1" -Name 'udareniya-golos' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Ударения — досдача' -ScriptArgs 'дубляж-готово\ударения-озвучка.tsv D:\Claude\Корзина\ударения-озвучка'
