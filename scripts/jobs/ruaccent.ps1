# Сравнение ударений RUAccent 1.5.8.3 и 1.6.0 на всём тексте (13.12.2026). Три шага через modeli.ps1, одна шкала по очереди.
$r = "D:\Дубляж\Crimson Desert"
$o = "$r\дубляж-готово\ruaccent-1.6"
$w = "$r\.venv-gpu\Lib\site-packages\ruaccent"
$stopf = "$r\дубляж-готово\СТОП-ruaccent"
New-Item -ItemType Directory -Force $o | Out-Null
$steps = @(
  @{ V = '.venv-ruaccent16'; T = 'Ударения 1/3: RUAccent 1.6.0'; A = ('raw "' + "$o\new.tsv" + '" "' + $w + '"') },
  @{ V = '.venv-gpu';        T = 'Ударения 2/3: RUAccent 1.5.8.3'; A = ('raw "' + "$o\old.tsv" + '"') },
  @{ V = '.venv-gpu';        T = 'Ударения 3/3: сравнение';        A = ('diff "' + "$o\old.tsv" + '" "' + "$o\new.tsv" + '"') }
)
foreach ($s in $steps) {
  & "$PSScriptRoot\modeli.ps1" -Name 'ruaccent' -Script 'сравнить_ruaccent.py' -Venv $s.V -Title $s.T -ScriptArgs $s.A
  if (Test-Path $stopf) { break }
}