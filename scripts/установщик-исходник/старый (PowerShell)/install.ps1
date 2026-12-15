# Неофициальная русская озвучка Crimson Desert — установщик.
# Пишет русский звук в архивы голоса игры (0006\*.paz и dlc\dlc_01\0006\*.paz) прямо на место английского.
# Пишет ТОЛЬКО туда, где лежит ровно тот английский оригинал, под который собрана озвучка:
# на другой версии игры такие места пропускаются, игра не портится.
# Вернуть английский: Steam → Crimson Desert → Свойства → Установленные файлы → Проверить целостность файлов.
param([string]$Game = '')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$host.UI.RawUI.WindowTitle = 'Русская озвучка Crimson Desert — установка'
$here = $PSScriptRoot

Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Collections.Generic;
using System.Security.Cryptography;
public static class DubPatch {
    // same — у игрока та же версия игры (0.pamt совпал): места реплик те же, пишем во все,
    // даже где сейчас не английский оригинал (старая сборка озвучки, реплики без известного оригинала «-»).
    public static int[] Apply(string game, string manifest, string data, bool dry, bool same) {
        int ok = 0, already = 0, other = 0, missing = 0;
        var lines = File.ReadAllLines(manifest);
        var byPaz = new Dictionary<string, List<string[]>>();
        for (int i = 1; i < lines.Length; i++) {
            var p = lines[i].Split('\t');
            if (p.Length < 7) continue;
            if (!byPaz.ContainsKey(p[0])) byPaz[p[0]] = new List<string[]>();
            byPaz[p[0]].Add(p);
        }
        using (var sha = SHA1.Create())
        using (var src = File.OpenRead(data)) {
            foreach (var kv in byPaz) {
                string paz = Path.Combine(game, kv.Key);
                if (!File.Exists(paz)) { missing += kv.Value.Count; continue; }
                var fi = new FileInfo(paz);
                DateTime c = fi.CreationTimeUtc, w = fi.LastWriteTimeUtc, a = fi.LastAccessTimeUtc;
                using (var f = new FileStream(paz, FileMode.Open, dry ? FileAccess.Read : FileAccess.ReadWrite)) {
                    foreach (var p in kv.Value) {
                        long off = long.Parse(p[1]); int slot = int.Parse(p[2]);
                        long doff = long.Parse(p[3]); int dlen = int.Parse(p[4]);
                        if (off + slot > f.Length) { other++; continue; }
                        var cur = new byte[slot];
                        f.Seek(off, SeekOrigin.Begin);
                        f.Read(cur, 0, slot);
                        string h = BitConverter.ToString(sha.ComputeHash(cur)).Replace("-", "").ToLowerInvariant();
                        if (h == p[6]) { already++; continue; }
                        if (h != p[5] && !same) { other++; continue; }
                        var buf = new byte[slot];
                        src.Seek(doff, SeekOrigin.Begin);
                        src.Read(buf, 0, dlen);
                        if (!dry) { f.Seek(off, SeekOrigin.Begin); f.Write(buf, 0, slot); }
                        ok++;
                    }
                }
                if (!dry) { fi.CreationTimeUtc = c; fi.LastWriteTimeUtc = w; fi.LastAccessTimeUtc = a; }
            }
        }
        return new int[] { ok, already, other, missing };
    }
}
'@

function Find-Game {
    $cands = @()
    try {
        $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction Stop).SteamPath -replace '/', '\'
        $cands += Join-Path $steam 'steamapps\common\Crimson Desert'
        $vdf = Join-Path $steam 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) {
            foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) {
                $cands += Join-Path ($m.Groups[1].Value -replace '\\\\', '\') 'steamapps\common\Crimson Desert'
            }
        }
    } catch {}
    foreach ($c in $cands) { if (Test-Path (Join-Path $c '0006')) { return $c } }
    return ''
}

Write-Host ''
Write-Host 'Неофициальная русская озвучка Crimson Desert (сгенерирована ИИ).'
Write-Host 'Это неофициальный фанатский контент, не созданный и не одобренный Pearl Abyss.'
Write-Host ''
if (-not $Game) { $Game = Find-Game }
while (-not $Game -or -not (Test-Path (Join-Path $Game '0006'))) {
    $Game = Read-Host 'Не нашёл игру. Вставь путь к папке Crimson Desert (где лежит папка 0006)'
    $Game = $Game.Trim('"', ' ')
}
Write-Host ('Игра: ' + $Game)
if (Get-Process | Where-Object { $_.ProcessName -match 'CrimsonDesert' }) {
    Write-Host 'Игра запущена — закрой Crimson Desert и запусти установку снова.'
    Read-Host 'Enter — выход'; exit
}
$total = @(0, 0, 0, 0)
foreach ($t in @('game', 'dlc')) {
    $man = Join-Path $here "manifest-$t.tsv"; $dat = Join-Path $here "data-$t.bin"
    if (-not (Test-Path $man)) { continue }
    # та же версия игры? — SHA-1 оглавления архива (0.pamt), озвучка его не меняет
    $same = $false
    $ver = Join-Path $here "version-$t.txt"
    if (Test-Path $ver) {
        $v = (Get-Content $ver -Encoding UTF8 | Select-Object -First 1).Split("`t")
        $pamt = Join-Path $Game $v[0]
        if (Test-Path $pamt) { $same = ((Get-FileHash $pamt -Algorithm SHA1).Hash.ToLower() -eq $v[1]) }
    }
    Write-Host ('Ставлю ' + $(if ($t -eq 'game') { 'основную игру' } else { 'DLC' }) + $(if ($same) { ' (версия игры та же)' } else { ' (версия игры другая — только проверенные места)' }) + '...')
    $r = [DubPatch]::Apply($Game, $man, $dat, $false, $same)
    for ($i = 0; $i -lt 4; $i++) { $total[$i] += $r[$i] }
}
Write-Host ''
Write-Host ('Записано реплик: {0}. Уже стояли: {1}.' -f $total[0], $total[1])
if ($total[2] -gt 0) {
    Write-Host ('Пропущено {0}: в игре там не тот английский звук — скорее всего, другая версия игры.' -f $total[2])
    Write-Host 'Если пропущено много — нужна озвучка, собранная под твою версию игры.'
}
if ($total[3] -gt 0) { Write-Host ('Нет файлов архива для {0} реплик (DLC не установлено?).' -f $total[3]) }
Write-Host ''
Write-Host 'Готово. Вернуть английский: Steam → Свойства игры → Проверить целостность файлов.'
Read-Host 'Enter — закрыть'
