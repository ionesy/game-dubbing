// Установщик неофициальной русской озвучки Crimson Desert — мастер с этапами (03.12.2026).
// Сборка: установщик-исходник\собрать.ps1 (csc из .NET Framework 4, C# 5 — без $"" и ?.).
// Данные лежат рядом с exe в папке data\: manifest-<game|dlc>.tsv, data-<game|dlc>.bin, version-<game|dlc>.txt.
// Пишет звук на место английского в архивах игры (0006\*.paz, dlc\dlc_01\0006\*.paz):
//  - версия игры та же (SHA-1 0.pamt совпал) — во все места;
//  - другая — только туда, где лежит ровно тот английский оригинал, под который собрана озвучка.
// По желанию сохраняет английский звук в <игра>\RU_voice_backup\, чтобы вернуть его этим же установщиком.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

static class Program {
    [STAThread]
    static void Main(string[] args) {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Wizard(args.Length > 0 ? args[0] : ""));
    }
}

class Pack {
    public string Tag, Title, PamtRel, PamtHash, Manifest, Data;
    public int Lines;
    public bool Found, Same;
}

class Result {
    public int Ok, Already, Other, Missing, Backed, Restored, SkippedPacks;
    public bool Stopped;
    public string Error;
}

class Wizard : Form {
    const string GUIDE = "https://crimsondesert.pearlabyss.com/Policy/policy/?policyNo=2";
    const string BACKUP_DIR = "RU_voice_backup";
    readonly string here = Path.GetDirectoryName(System.Reflection.Assembly.GetExecutingAssembly().Location);
    readonly string dataDir;
    readonly List<Pack> packs = new List<Pack>();
    readonly Font fBody = new Font("Segoe UI", 9.5f);
    readonly Font fBold = new Font("Segoe UI", 11f, FontStyle.Bold);

    Panel[] pages;
    int page;
    Label hTitle, hSub;
    Button back, next, cancel;
    CheckBox agree, backupBox;
    TextBox pathBox;
    ComboBox found;
    Label folderInfo, readyText, progText, doneText;
    Button removeBtn;
    ProgressBar bar;
    string game = "";
    bool removeMode, working, finished;
    volatile bool stop;
    long backupNeed;

    public Wizard(string startPath) {
        dataDir = Directory.Exists(Path.Combine(here, "data")) ? Path.Combine(here, "data") : here;
        LoadPacks();
        Text = "Русская озвучка Crimson Desert — установка";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.Dpi;
        AutoScaleDimensions = new SizeF(96f, 96f);
        ClientSize = new Size(660, 470);
        Font = fBody;
        BackColor = SystemColors.Control;
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

        var head = new Panel { Location = new Point(0, 0), Size = new Size(660, 64), BackColor = Color.White };
        hTitle = new Label { Location = new Point(20, 10), Size = new Size(620, 24), Font = fBold };
        hSub = new Label { Location = new Point(34, 36), Size = new Size(600, 20) };
        head.Controls.Add(hTitle);
        head.Controls.Add(hSub);
        Controls.Add(head);
        Controls.Add(new Label { Location = new Point(0, 64), Size = new Size(660, 2), BorderStyle = BorderStyle.Fixed3D });
        Controls.Add(new Label { Location = new Point(0, 418), Size = new Size(660, 2), BorderStyle = BorderStyle.Fixed3D });
        back = new Button { Text = "< Назад", Location = new Point(368, 430), Size = new Size(88, 28) };
        next = new Button { Text = "Далее >", Location = new Point(458, 430), Size = new Size(88, 28) };
        cancel = new Button { Text = "Отмена", Location = new Point(558, 430), Size = new Size(88, 28) };
        back.Click += delegate { Go(page - 1); };
        next.Click += delegate { OnNext(); };
        cancel.Click += delegate { Close(); };
        Controls.Add(back);
        Controls.Add(next);
        Controls.Add(cancel);
        AcceptButton = next;

        pages = new Panel[] { PageWelcome(), PageTerms(), PageFolder(), PageReady(), PageProgress(), PageDone() };
        foreach (var p in pages) { p.Location = new Point(20, 78); p.Size = new Size(620, 330); p.Visible = false; Controls.Add(p); }
        FormClosing += OnClosing;

        var cands = Detect();
        foreach (var c in cands) found.Items.Add(c);
        if (found.Items.Count > 0) found.SelectedIndex = 0;
        if (startPath.Length > 0) pathBox.Text = startPath;
        else if (cands.Count == 0) CheckFolder();
        Go(startPath.Length > 0 ? 2 : 0);
    }

    // ---------- страницы ----------
    Label Para(Panel p, string text, int y, int h) {
        var l = new Label { Text = text, Location = new Point(0, y), Size = new Size(620, h) };
        p.Controls.Add(l);
        return l;
    }

    Panel PageWelcome() {
        var p = new Panel();
        Para(p, "Этот мастер установит русскую озвучку для Crimson Desert и дополнения (DLC).\n\n" +
                "•  Около 72 000 реплик персонажей звучат по-русски — по официальному русскому переводу игры.\n" +
                "•  Голоса созданы нейросетью. Это неофициальная фанатская озвучка.\n" +
                "•  Субтитры и интерфейс остаются официальными.\n" +
                "•  Крики, стоны и смех оставлены оригинальными.\n" +
                "•  Работает с любой копией игры: установщик сам ищет папку игры, её можно указать и вручную.\n\n" +
                "Перед установкой закройте игру.\n\n" +
                "Нажмите «Далее», чтобы продолжить.", 0, 320);
        return p;
    }

    Panel PageTerms() {
        var p = new Panel();
        var box = new TextBox {
            Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, BackColor = Color.White,
            Location = new Point(0, 0), Size = new Size(620, 236), Font = fBody,
            Text = "НЕОФИЦИАЛЬНАЯ ФАНАТСКАЯ ОЗВУЧКА\r\n\r\n" +
                   "1. Эта озвучка — неофициальный фанатский контент. Она не создана, не одобрена и не поддерживается " +
                   "Pearl Abyss.\r\n" +
                   "This is unofficial content which contains copyrighted materials and IP from Pearl Abyss, " +
                   "and is not official/endorsed content.\r\n\r\n" +
                   "2. Crimson Desert, её персонажи, тексты и другие материалы игры принадлежат Pearl Abyss.\r\n\r\n" +
                   "3. Озвучка распространяется только бесплатно. Её нельзя продавать, брать плату за доступ к ней " +
                   "или выдавать как награду за платную подписку: по правилам Pearl Abyss для фанатского контента " +
                   "материалы игры можно использовать только в личных некоммерческих целях. Если вы заплатили за эту " +
                   "озвучку — вас обманули.\r\n\r\n" +
                   "4. Голоса сгенерированы нейросетью по официальному русскому переводу игры. Это не голоса " +
                   "официальных актёров и не официальная локализация.\r\n\r\n" +
                   "5. Установщик изменяет звуковые архивы игры. Вы устанавливаете озвучку на свой риск; автор не " +
                   "отвечает за возможные проблемы с игрой.\r\n\r\n" +
                   "6. Вернуть английскую озвучку можно этим же установщиком (кнопка «Удалить русскую озвучку» — если " +
                   "при установке сохранена резервная копия) или проверкой целостности файлов игры в Steam или в " +
                   "вашем лаунчере."
        };
        p.Controls.Add(box);
        var link = new LinkLabel { Text = "Правила Pearl Abyss для фанатского контента (Fan Content Guidelines)",
                                   Location = new Point(0, 244), Size = new Size(620, 20) };
        link.LinkClicked += delegate { Open(GUIDE); };
        p.Controls.Add(link);
        agree = new CheckBox { Text = "Я прочитал(а) условия и согласен(на) с ними", Location = new Point(0, 276),
                               Size = new Size(620, 24) };
        agree.CheckedChanged += delegate { UpdateButtons(); };
        p.Controls.Add(agree);
        return p;
    }

    Panel PageFolder() {
        var p = new Panel();
        Para(p, "Укажите папку, в которую установлена Crimson Desert (в ней есть папка 0006). Подойдёт игра из Steam, " +
                "другого магазина или папка, куда игра просто скопирована.", 0, 40);
        p.Controls.Add(new Label { Text = "Найдено на компьютере:", Location = new Point(0, 48), Size = new Size(160, 20) });
        found = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Location = new Point(160, 45), Size = new Size(460, 24) };
        found.SelectedIndexChanged += delegate { if (found.SelectedItem != null) pathBox.Text = (string)found.SelectedItem; };
        p.Controls.Add(found);
        p.Controls.Add(new Label { Text = "Папка игры:", Location = new Point(0, 82), Size = new Size(160, 20) });
        pathBox = new TextBox { Location = new Point(160, 79), Size = new Size(366, 24) };
        pathBox.TextChanged += delegate { CheckFolder(); };
        p.Controls.Add(pathBox);
        var browse = new Button { Text = "Обзор…", Location = new Point(532, 78), Size = new Size(88, 26) };
        browse.Click += delegate { Browse(); };
        p.Controls.Add(browse);
        folderInfo = new Label { Location = new Point(0, 114), Size = new Size(620, 110) };
        p.Controls.Add(folderInfo);
        backupBox = new CheckBox { Checked = true, Location = new Point(0, 228), Size = new Size(620, 40),
                                   Text = "Сохранить английскую озвучку в папке игры, чтобы потом вернуть её этим " +
                                          "установщиком (займёт ещё около 1,7 ГБ)" };
        backupBox.CheckedChanged += delegate { CheckFolder(); };
        p.Controls.Add(backupBox);
        removeBtn = new Button { Text = "Удалить русскую озвучку (вернуть английскую)", Location = new Point(0, 280),
                                 Size = new Size(330, 30), Visible = false };
        removeBtn.Click += delegate { StartRemove(); };
        p.Controls.Add(removeBtn);
        return p;
    }

    Panel PageReady() {
        var p = new Panel();
        readyText = Para(p, "", 0, 320);
        return p;
    }

    Panel PageProgress() {
        var p = new Panel();
        progText = Para(p, "Подготовка…", 0, 60);
        bar = new ProgressBar { Location = new Point(0, 70), Size = new Size(620, 26), Maximum = 1000 };
        p.Controls.Add(bar);
        Para(p, "Не закрывайте окно и не запускайте игру, пока идёт установка.", 110, 40);
        return p;
    }

    Panel PageDone() {
        var p = new Panel();
        doneText = Para(p, "", 0, 320);
        return p;
    }

    // ---------- навигация ----------
    void Go(int n) {
        if (n < 0 || n >= pages.Length) return;
        page = n;
        for (int i = 0; i < pages.Length; i++) pages[i].Visible = i == n;
        string[] t = { "Добро пожаловать", "Важно прочитать", "Папка с игрой", "Всё готово к установке", "Установка", "Готово" };
        string[] s = { "Неофициальная русская озвучка Crimson Desert", "Условия использования неофициальной озвучки",
                       "Где установлена Crimson Desert", "Проверьте, всё ли верно", "Идёт запись озвучки в файлы игры", "" };
        hTitle.Text = removeMode && n >= 4 ? (n == 4 ? "Удаление" : "Готово") : t[n];
        hSub.Text = removeMode && n == 4 ? "Возвращаю английскую озвучку" : s[n];
        if (n == 3) FillReady();
        UpdateButtons();
    }

    void UpdateButtons() {
        back.Enabled = page > 0 && page < 4;
        cancel.Enabled = page < 5;
        cancel.Text = page == 4 ? "Прервать" : "Отмена";
        next.Text = page == 3 ? "Установить" : page == 5 ? "Готово" : "Далее >";
        next.Enabled = page == 0 || (page == 1 && agree.Checked) || (page == 2 && game.Length > 0) || page == 3 || page == 5;
        if (page == 4) next.Enabled = false;
    }

    void OnNext() {
        if (page == 5) { finished = true; Close(); return; }
        if (page == 2 && !CanWrite()) return;
        if (page == 3) { StartInstall(); return; }
        Go(page + 1);
    }

    void OnClosing(object sender, FormClosingEventArgs e) {
        if (finished || page == 5) return;
        if (working) {
            if (MessageBox.Show(this, "Прервать? Уже записанные реплики останутся в игре, остальные — английскими.",
                                Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes) stop = true;
            e.Cancel = true;
            return;
        }
        if (page > 0 && MessageBox.Show(this, "Выйти из установки?", Text, MessageBoxButtons.YesNo,
                                        MessageBoxIcon.Question) != DialogResult.Yes) e.Cancel = true;
    }

    // ---------- данные и папка игры ----------
    void LoadPacks() {
        string[] tags = { "game", "dlc" };
        string[] titles = { "Основная игра", "Дополнение (DLC)" };
        for (int i = 0; i < 2; i++) {
            var pk = new Pack { Tag = tags[i], Title = titles[i],
                                Manifest = Path.Combine(dataDir, "manifest-" + tags[i] + ".tsv"),
                                Data = Path.Combine(dataDir, "data-" + tags[i] + ".bin") };
            if (!File.Exists(pk.Manifest) || !File.Exists(pk.Data)) continue;
            pk.PamtRel = tags[i] == "game" ? @"0006\0.pamt" : @"dlc\dlc_01\0006\0.pamt";
            var ver = Path.Combine(dataDir, "version-" + tags[i] + ".txt");
            if (File.Exists(ver)) {
                var v = File.ReadAllLines(ver)[0].Split('\t');
                pk.PamtRel = v[0];
                pk.PamtHash = v[1].Trim().ToLowerInvariant();
            }
            foreach (var l in File.ReadLines(pk.Manifest)) pk.Lines++;
            pk.Lines--;
            packs.Add(pk);
        }
    }

    static bool IsGame(string p) {
        try { return p.Length > 0 && File.Exists(Path.Combine(p, @"0006\0.pamt")); } catch { return false; }
    }

    // папка, которую указал человек, — или папка игры выше/ниже неё
    static string GameRoot(string p) {
        try {
            p = p.Trim().Trim('"');
            if (p.Length == 0 || !Directory.Exists(p)) return "";
            var d = new DirectoryInfo(p);
            for (var x = d; x != null; x = x.Parent) if (IsGame(x.FullName)) return x.FullName;
            foreach (var sub in d.GetDirectories()) {
                if (IsGame(sub.FullName)) return sub.FullName;
                try { foreach (var sub2 in sub.GetDirectories()) if (IsGame(sub2.FullName)) return sub2.FullName; } catch { }
            }
        } catch { }
        return "";
    }

    static List<string> Detect() {
        var res = new List<string>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        Action<string> add = delegate(string p) {
            try {
                if (string.IsNullOrEmpty(p)) return;
                p = Path.GetFullPath(p.Replace('/', '\\'));
                if (IsGame(p) && seen.Add(p)) res.Add(RealCase(p));
            } catch { }
        };
        // Steam
        string[][] keys = {
            new[] { @"HKEY_CURRENT_USER\Software\Valve\Steam", "SteamPath" },
            new[] { @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath" },
            new[] { @"HKEY_LOCAL_MACHINE\SOFTWARE\Valve\Steam", "InstallPath" } };
        foreach (var k in keys) {
            try {
                var v = Registry.GetValue(k[0], k[1], null) as string;
                if (v == null) continue;
                v = v.Replace('/', '\\');
                add(Path.Combine(v, @"steamapps\common\Crimson Desert"));
                var vdf = Path.Combine(v, @"steamapps\libraryfolders.vdf");
                if (File.Exists(vdf))
                    foreach (Match m in Regex.Matches(File.ReadAllText(vdf), "\"path\"\\s+\"([^\"]+)\""))
                        add(Path.Combine(m.Groups[1].Value.Replace(@"\\", @"\"), @"steamapps\common\Crimson Desert"));
            } catch { }
        }
        // Epic Games
        try {
            var epic = @"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests";
            if (Directory.Exists(epic))
                foreach (var f in Directory.GetFiles(epic, "*.item")) {
                    var t = File.ReadAllText(f);
                    if (t.IndexOf("Crimson", StringComparison.OrdinalIgnoreCase) < 0) continue;
                    var m = Regex.Match(t, "\"InstallLocation\"\\s*:\\s*\"([^\"]+)\"");
                    if (m.Success) add(m.Groups[1].Value.Replace(@"\\", @"\"));
                }
        } catch { }
        // GOG
        foreach (var gk in new[] { @"SOFTWARE\WOW6432Node\GOG.com\Games", @"SOFTWARE\GOG.com\Games" }) {
            try {
                using (var k = Registry.LocalMachine.OpenSubKey(gk)) {
                    if (k == null) continue;
                    foreach (var n in k.GetSubKeyNames())
                        using (var s = k.OpenSubKey(n)) {
                            var name = s.GetValue("gameName") as string;
                            if (name != null && name.IndexOf("Crimson", StringComparison.OrdinalIgnoreCase) >= 0)
                                add(s.GetValue("path") as string);
                        }
                }
            } catch { }
        }
        // обычные места на всех дисках
        string[] rels = { "Crimson Desert", @"Games\Crimson Desert", @"Games\CrimsonDesert", @"Игры\Crimson Desert",
                          @"SteamLibrary\steamapps\common\Crimson Desert", @"Steam\steamapps\common\Crimson Desert",
                          @"Games\Steam\steamapps\common\Crimson Desert", @"Program Files\Crimson Desert",
                          @"Program Files (x86)\Steam\steamapps\common\Crimson Desert", @"Program Files\Epic Games\CrimsonDesert",
                          @"Epic Games\CrimsonDesert", @"Epic Games\Crimson Desert", @"GOG Games\Crimson Desert",
                          @"XboxGames\Crimson Desert\Content" };
        foreach (var d in DriveInfo.GetDrives()) {
            try {
                if (d.DriveType != DriveType.Fixed || !d.IsReady) continue;
                foreach (var r in rels) add(Path.Combine(d.Name, r));
            } catch { }
        }
        return res;
    }

    // путь с настоящими заглавными буквами (Steam хранит его строчными)
    static string RealCase(string p) {
        try {
            var d = new DirectoryInfo(p);
            if (d.Parent == null) return d.FullName.ToUpperInvariant();
            var parent = RealCase(d.Parent.FullName);
            foreach (var s in new DirectoryInfo(parent).GetDirectories(d.Name)) return Path.Combine(parent, s.Name);
            return Path.Combine(parent, d.Name);
        } catch { return p; }
    }

    void Browse() {
        using (var dlg = new FolderBrowserDialog()) {
            dlg.Description = "Выберите папку Crimson Desert (в ней есть папка 0006)";
            dlg.ShowNewFolderButton = false;
            if (pathBox.Text.Length > 0 && Directory.Exists(pathBox.Text)) dlg.SelectedPath = pathBox.Text;
            if (dlg.ShowDialog(this) == DialogResult.OK) pathBox.Text = dlg.SelectedPath;
        }
    }

    static string Sha1File(string path) {
        using (var sha = SHA1.Create())
        using (var f = File.OpenRead(path))
            return Hex(sha.ComputeHash(f));
    }

    static string Hex(byte[] b) {
        return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant();
    }

    void CheckFolder() {
        if (pathBox == null) return;
        game = GameRoot(pathBox.Text);
        removeBtn.Visible = false;
        if (game.Length == 0) {
            folderInfo.ForeColor = Color.Firebrick;
            folderInfo.Text = pathBox.Text.Trim().Length == 0
                ? "Игру не удалось найти автоматически. Нажмите «Обзор…» и выберите папку Crimson Desert."
                : "В этой папке нет игры: не найдена папка 0006 с файлом 0.pamt. Выберите папку, в которую установлена " +
                  "Crimson Desert.";
            UpdateButtons();
            return;
        }
        var sb = new StringBuilder();
        sb.Append("Игра найдена: " + game + "\n");
        backupNeed = 0;
        foreach (var pk in packs) {
            var pamt = Path.Combine(game, pk.PamtRel);
            pk.Found = File.Exists(pamt);
            pk.Same = false;
            if (!pk.Found) { sb.Append("•  " + pk.Title + ": не установлено — пропущу.\n"); continue; }
            try { pk.Same = pk.PamtHash != null && Sha1File(pamt) == pk.PamtHash; } catch { }
            sb.Append("•  " + pk.Title + ": " + (pk.Same
                ? "версия игры совпадает — будут установлены все реплики."
                : "версия игры другая — будут установлены только реплики, звук которых в игре не менялся.") + "\n");
            backupNeed += new FileInfo(pk.Data).Length;
        }
        if (HasBackup()) {
            removeBtn.Visible = true;
            sb.Append("•  Найдена резервная копия английской озвучки — её можно вернуть кнопкой ниже.\n");
        }
        if (backupBox.Checked) {
            try {
                var free = new DriveInfo(Path.GetPathRoot(game)).AvailableFreeSpace;
                if (free < backupNeed + 300L * 1024 * 1024)
                    sb.Append("•  Мало места на диске для резервной копии (нужно около " + Gb(backupNeed) + ").\n");
            } catch { }
        }
        folderInfo.ForeColor = SystemColors.ControlText;
        folderInfo.Text = sb.ToString();
        UpdateButtons();
    }

    bool HasBackup() {
        try {
            foreach (var tag in new[] { "game", "dlc" }) {
                var f = new FileInfo(Path.Combine(Path.Combine(game, BACKUP_DIR), "backup-" + tag + ".tsv"));
                if (f.Exists && f.Length > 0) return true;
            }
        } catch { }
        return false;
    }

    static string Gb(long b) {
        return (b / 1073741824.0).ToString("0.0") + " ГБ";
    }

    bool CanWrite() {
        if (GameRunning()) {
            MessageBox.Show(this, "Игра запущена. Закройте Crimson Desert и нажмите «Далее» ещё раз.", Text,
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return false;
        }
        try {
            foreach (var pk in packs) {
                if (!pk.Found) continue;
                var dir = Path.GetDirectoryName(Path.Combine(game, pk.PamtRel));
                var paz = Directory.GetFiles(dir, "*.paz");
                if (paz.Length > 0) using (new FileStream(paz[0], FileMode.Open, FileAccess.ReadWrite, FileShare.Read)) { }
            }
            if (backupBox.Checked) {
                var b = Path.Combine(game, BACKUP_DIR);
                Directory.CreateDirectory(b);
                File.WriteAllText(Path.Combine(b, "test.tmp"), "");
                File.Delete(Path.Combine(b, "test.tmp"));
            }
            return true;
        } catch (UnauthorizedAccessException) {
            if (MessageBox.Show(this, "Нет прав на запись в папку игры. Перезапустить установщик от имени администратора?",
                                Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes) {
                try {
                    Process.Start(new ProcessStartInfo(Application.ExecutablePath, "\"" + game + "\"") { Verb = "runas" });
                    finished = true;
                    Close();
                } catch { }
            }
            return false;
        } catch (IOException ex) {
            MessageBox.Show(this, "Файлы игры заняты другой программой (игра или лаунчер обновляет её?).\n\n" + ex.Message,
                            Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return false;
        }
    }

    static bool GameRunning() {
        foreach (var p in Process.GetProcesses()) {
            try { if (p.ProcessName.IndexOf("CrimsonDesert", StringComparison.OrdinalIgnoreCase) >= 0) return true; }
            catch { }
        }
        return false;
    }

    void FillReady() {
        var sb = new StringBuilder();
        sb.Append("Папка игры:\n    " + game + "\n\n");
        foreach (var pk in packs)
            sb.Append(pk.Title + ": " + (!pk.Found ? "не установлено, пропускаю" :
                      pk.Lines.ToString("N0") + " реплик" + (pk.Same ? "" : " (другая версия игры — только проверенные места)")) + "\n");
        sb.Append("\nРезервная копия английской озвучки: " + (backupBox.Checked
            ? "да — в папке " + BACKUP_DIR + " внутри папки игры"
            : "нет — вернуть английский можно будет только проверкой файлов в Steam или лаунчере") + "\n\n");
        sb.Append("Установка займёт от одной до нескольких минут.\nНажмите «Установить».");
        readyText.Text = sb.ToString();
    }

    // ---------- установка и удаление ----------
    void StartInstall() {
        if (GameRunning()) {
            MessageBox.Show(this, "Игра запущена. Закройте Crimson Desert и нажмите «Установить» ещё раз.", Text,
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        removeMode = false;
        Run(Install);
    }

    void StartRemove() {
        if (GameRunning()) {
            MessageBox.Show(this, "Игра запущена. Закройте Crimson Desert и попробуйте ещё раз.", Text,
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        if (MessageBox.Show(this, "Вернуть английскую озвучку из резервной копии и удалить русскую?", Text,
                            MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        if (!CanWrite()) return;
        removeMode = true;
        Run(Restore);
    }

    void Run(Func<Result> job) {
        working = true;
        stop = false;
        Go(4);
        var t = new Thread(delegate() {
            Result r;
            try { r = job(); } catch (Exception ex) { r = new Result { Error = ex.Message }; }
            BeginInvoke((Action)delegate { working = false; ShowDone(r); });
        });
        t.IsBackground = true;
        t.Start();
    }

    void Progress(long done, long total, string what) {
        int v = total > 0 ? (int)(1000 * done / total) : 0;
        BeginInvoke((Action)delegate {
            bar.Value = Math.Min(1000, Math.Max(0, v));
            progText.Text = what + "\n" + done.ToString("N0") + " из " + total.ToString("N0");
        });
    }

    static Dictionary<string, List<string[]>> ByPaz(IEnumerable<string> lines, int minCols, out int n) {
        var d = new Dictionary<string, List<string[]>>();
        n = 0;
        foreach (var l in lines) {
            var p = l.Split('\t');
            if (p.Length < minCols || p[0] == "paz") continue;
            List<string[]> lst;
            if (!d.TryGetValue(p[0], out lst)) { lst = new List<string[]>(); d[p[0]] = lst; }
            lst.Add(p);
            n++;
        }
        return d;
    }

    Result Install() {
        var r = new Result();
        long total = 0, done = 0;
        foreach (var pk in packs) if (pk.Found) total += pk.Lines;
        var bdir = Path.Combine(game, BACKUP_DIR);
        bool backup = backupBox.Checked;
        using (var sha = SHA1.Create()) {
            foreach (var pk in packs) {
                if (!pk.Found) continue;
                int n;
                var groups = ByPaz(File.ReadLines(pk.Manifest), 7, out n);
                FileStream bdat = null;
                StreamWriter bidx = null;
                var bkeys = new HashSet<string>();
                if (backup) {
                    Directory.CreateDirectory(bdir);
                    var idx = Path.Combine(bdir, "backup-" + pk.Tag + ".tsv");
                    if (File.Exists(idx)) foreach (var l in File.ReadLines(idx)) {
                        var p = l.Split('\t');
                        if (p.Length >= 5) bkeys.Add(p[0] + "|" + p[1]);
                    }
                        var ver = Path.Combine(bdir, "version-" + pk.Tag + ".txt");
                    if (!File.Exists(ver))
                        File.WriteAllText(ver, pk.PamtRel + "\t" + Sha1File(Path.Combine(game, pk.PamtRel)) + "\n");
                    bdat = new FileStream(Path.Combine(bdir, "backup-" + pk.Tag + ".bin"), FileMode.Append, FileAccess.Write);
                    bidx = new StreamWriter(idx, true, new UTF8Encoding(false));
                }
                try {
                    using (var src = File.OpenRead(pk.Data)) {
                        foreach (var kv in groups) {
                            var paz = Path.Combine(game, kv.Key);
                            if (!File.Exists(paz)) { r.Missing += kv.Value.Count; done += kv.Value.Count; continue; }
                            var fi = new FileInfo(paz);
                            DateTime c = fi.CreationTimeUtc, w = fi.LastWriteTimeUtc, a = fi.LastAccessTimeUtc;
                            using (var f = new FileStream(paz, FileMode.Open, FileAccess.ReadWrite, FileShare.Read)) {
                                foreach (var p in kv.Value) {
                                    if (stop) break;
                                    long off = long.Parse(p[1]); int slot = int.Parse(p[2]);
                                    long doff = long.Parse(p[3]); int dlen = int.Parse(p[4]);
                                    done++;
                                    if (done % 250 == 0) Progress(done, total, "Устанавливаю: " + pk.Title);
                                    if (off + slot > f.Length || dlen > slot) { r.Other++; continue; }
                                    var cur = new byte[slot];
                                    f.Seek(off, SeekOrigin.Begin);
                                    ReadFull(f, cur, slot);
                                    var h = Hex(sha.ComputeHash(cur));
                                    if (h == p[6]) { r.Already++; continue; }
                                    bool english = h == p[5];
                                    if (!english && !pk.Same) { r.Other++; continue; }
                                    var key = p[0] + "|" + p[1];
                                    // в копию — только английский: проверенный оригинал или «-» на той же версии игры
                                    if (backup && !bkeys.Contains(key) && (english || p[5] == "-")) {
                                        long boff = bdat.Length;
                                        bdat.Write(cur, 0, slot);
                                        bdat.Flush();
                                        bidx.WriteLine(p[0] + "\t" + p[1] + "\t" + slot + "\t" + boff + "\t" + h);
                                        bkeys.Add(key);
                                        r.Backed++;
                                    }
                                    var buf = new byte[slot];
                                    src.Seek(doff, SeekOrigin.Begin);
                                    ReadFull(src, buf, dlen);
                                    f.Seek(off, SeekOrigin.Begin);
                                    f.Write(buf, 0, slot);
                                    r.Ok++;
                                }
                            }
                            fi.CreationTimeUtc = c; fi.LastWriteTimeUtc = w; fi.LastAccessTimeUtc = a;
                            if (stop) break;
                        }
                    }
                } finally {
                    if (bidx != null) bidx.Dispose();
                    if (bdat != null) {
                        bool empty = bdat.Length == 0;
                        bdat.Dispose();
                        if (empty) {     // копировать было нечего (всё уже стояло) — пустую копию не оставляем
                            foreach (var x in new[] { "backup-", "version-" })
                                foreach (var ext in new[] { ".bin", ".tsv", ".txt" }) {
                                    var fp = Path.Combine(bdir, x + pk.Tag + ext);
                                    if (File.Exists(fp)) File.Delete(fp);
                                }
                            try { if (Directory.GetFiles(bdir).Length == 0) Directory.Delete(bdir); } catch { }
                        }
                    }
                }
                if (stop) { r.Stopped = true; break; }
            }
        }
        Progress(total, total, "Готово");
        return r;
    }

    Result Restore() {
        var r = new Result();
        var bdir = Path.Combine(game, BACKUP_DIR);
        var lists = new List<KeyValuePair<string, Dictionary<string, List<string[]>>>>();
        long total = 0, done = 0;
        foreach (var tag in new[] { "game", "dlc" }) {
            var idx = Path.Combine(bdir, "backup-" + tag + ".tsv");
            if (!File.Exists(idx)) continue;
            var ver = Path.Combine(bdir, "version-" + tag + ".txt");
            if (File.Exists(ver)) {
                var v = File.ReadAllLines(ver)[0].Split('\t');
                var pamt = Path.Combine(game, v[0]);
                if (!File.Exists(pamt) || Sha1File(pamt) != v[1].Trim()) { r.SkippedPacks++; continue; }
            }
            int n;
            lists.Add(new KeyValuePair<string, Dictionary<string, List<string[]>>>(tag, ByPaz(File.ReadLines(idx), 5, out n)));
            total += n;
        }
        foreach (var kvt in lists) {
            using (var bin = File.OpenRead(Path.Combine(bdir, "backup-" + kvt.Key + ".bin"))) {
                foreach (var kv in kvt.Value) {
                    var paz = Path.Combine(game, kv.Key);
                    if (!File.Exists(paz)) { done += kv.Value.Count; continue; }
                    var fi = new FileInfo(paz);
                    DateTime c = fi.CreationTimeUtc, w = fi.LastWriteTimeUtc, a = fi.LastAccessTimeUtc;
                    using (var f = new FileStream(paz, FileMode.Open, FileAccess.ReadWrite, FileShare.Read)) {
                        foreach (var p in kv.Value) {
                            long off = long.Parse(p[1]); int slot = int.Parse(p[2]); long boff = long.Parse(p[3]);
                            done++;
                            if (done % 250 == 0) Progress(done, total, "Возвращаю английскую озвучку");
                            if (off + slot > f.Length) continue;
                            var buf = new byte[slot];
                            bin.Seek(boff, SeekOrigin.Begin);
                            ReadFull(bin, buf, slot);
                            f.Seek(off, SeekOrigin.Begin);
                            f.Write(buf, 0, slot);
                            r.Restored++;
                        }
                    }
                    fi.CreationTimeUtc = c; fi.LastWriteTimeUtc = w; fi.LastAccessTimeUtc = a;
                }
            }
            File.Delete(Path.Combine(bdir, "backup-" + kvt.Key + ".bin"));
            File.Delete(Path.Combine(bdir, "backup-" + kvt.Key + ".tsv"));
            File.Delete(Path.Combine(bdir, "version-" + kvt.Key + ".txt"));
        }
        try { if (Directory.GetFiles(bdir).Length == 0) Directory.Delete(bdir); } catch { }
        Progress(total, total, "Готово");
        return r;
    }

    static void ReadFull(Stream s, byte[] buf, int len) {
        int got = 0;
        while (got < len) {
            int k = s.Read(buf, got, len - got);
            if (k <= 0) break;
            got += k;
        }
    }

    void ShowDone(Result r) {
        var sb = new StringBuilder();
        if (r.Error != null) {
            sb.Append("Произошла ошибка:\n" + r.Error + "\n\n");
            sb.Append("Уже записанные реплики остались в игре. Попробуйте запустить установщик ещё раз " +
                      "(от имени администратора, если игра в Program Files).\n");
        } else if (removeMode) {
            sb.Append("Английская озвучка возвращена: " + r.Restored.ToString("N0") + " реплик.\n\n");
            if (r.SkippedPacks > 0)
                sb.Append("Часть резервной копии не подошла: игра обновилась после установки озвучки. Чтобы вернуть " +
                          "английский полностью, проверьте целостность файлов в Steam или лаунчере.\n");
        } else {
            sb.Append(r.Stopped ? "Установка прервана.\n\n" : "Русская озвучка установлена.\n\n");
            sb.Append("Записано реплик: " + r.Ok.ToString("N0") + "\n");
            if (r.Already > 0) sb.Append("Уже стояли: " + r.Already.ToString("N0") + "\n");
            if (r.Other > 0)
                sb.Append("Пропущено: " + r.Other.ToString("N0") + " — в вашей версии игры там другой звук. " +
                          "Если пропущено много, нужна озвучка, собранная под вашу версию игры.\n");
            if (r.Missing > 0) sb.Append("Нет файлов архива для " + r.Missing.ToString("N0") + " реплик.\n");
            if (r.Backed > 0) sb.Append("Английская озвучка сохранена в папке " + BACKUP_DIR + ".\n");
            sb.Append("\nКак вернуть английскую озвучку: запустите этот установщик и нажмите «Удалить русскую озвучку» " +
                      "на шаге выбора папки, или проверьте целостность файлов игры в Steam / лаунчере.\n\n");
            sb.Append("После обновления игры русская озвучка может пропасть — запустите установщик снова.\n");
        }
        doneText.Text = sb.ToString();
        Go(5);
    }

    static void Open(string url) {
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); } catch { }
    }
}
