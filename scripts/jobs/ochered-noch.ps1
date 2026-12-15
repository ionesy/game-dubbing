# Ночная очередь 12.12.2026: ждёт конца «английского начала», потом — ударения тем же голосом (98 реплик, в пробную папку).
$j = $PSScriptRoot
function Wait-Job2($name) {
    while ($true) {
        $f = Join-Path $j "$name.status.json"
        if (Test-Path $f) {
            $s = Get-Content $f -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($s.state -ne 'running') { return }
        }
        Start-Sleep 60
    }
}
Wait-Job2 'angl-nachalo'
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-Command','Start-Sleep 5; & ''D:\Claude\Шкала процессов\открыть.ps1'' -Status ''D:\Дубляж\Crimson Desert\jobs\udareniya-golos.status.json'''
& "$j\modeli.ps1" -Name 'udareniya-golos' -Script 'тот_же_голос.py' -Venv '.venv-gpu' -Title 'Ударения — 98 реплик тем же голосом' -ScriptArgs 'дубляж-готово\ударения-озвучка.tsv D:\Claude\Корзина\ударения-озвучка'
