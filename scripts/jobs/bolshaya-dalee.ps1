# Большая проверка, очередь (12.12.2026): ждёт конца «распознавания» → ударения-омографы;
# ждёт конца «звука» → отчёт и прослушка (Примеры\Большая проверка). Скрыто, каждый шаг — своя полоса на шкале.
$j = $PSScriptRoot
function State([string]$n) {
    try { (Get-Content "$j\$n.status.json" -Raw -Encoding UTF8 | ConvertFrom-Json).state } catch { 'running' }
}
while ((State 'bolshaya-gpu') -eq 'running') { Start-Sleep 60 }
& "D:\Claude\Шкала процессов\открыть.ps1" -Status "$j\bolshaya-udareniya.status.json"
& "$j\modeli.ps1" -Name 'bolshaya-udareniya' -Script 'большая_проверка.py' -Venv '.venv-gpu' -ScriptArgs 'ударения' -Title 'Большая проверка — ударения'
while ((State 'bolshaya-zvuk') -eq 'running') { Start-Sleep 60 }
& "D:\Claude\Шкала процессов\открыть.ps1" -Status "$j\bolshaya-otchet.status.json"
& "$j\modeli.ps1" -Name 'bolshaya-otchet' -Script 'большая_проверка.py' -Venv '.venv-gpu' -ScriptArgs 'отчёт --прослушка' -Title 'Большая проверка — отчёт и прослушка'
