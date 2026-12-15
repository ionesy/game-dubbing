# Game dubbing — русский дубляж игр нейросетью

Скилл для Claude Code и рабочие скрипты: русская озвучка игр клоном голоса по английскому оригиналу
(F5-TTS Russian, RUAccent, Whisper), от разбора архивов игры до сборки мода и выкладки на Nexus.
Собрано на Crimson Desert (~72 тыс. реплик, декабрь 2026).

## Что внутри
- `skill\` — сам скилл `game-dubbing`: `SKILL.md` (порядок работы), `references\` (неполадки, установка,
  проверки, сборка, Nexus, грабли), `русский\` (правила русского текста: ударения, ё, омографы, все/всё, род).
- `scripts\дубляж\` — генератор, проверки, правки, сборка (из `Crimson Desert\дубляж\`).
- `scripts\jobs\` — долгие задачи PowerShell со шкалой «Процессы».
- `scripts\установщик-исходник\` — C#-исходник exe-установщика мода.
- `scripts\инструменты\` — обёртки (DNSMOS) и справка vgmstream.

**Не входит** (ставится заново по `skill\references\установка.md`): Python-окружение `.venv-gpu`, модели
(F5-TTS Russian — лицензия CC-BY-NC, только некоммерчески; Whisper, vocos, RUAccent), Wwise, vgmstream,
файлы и тексты игр, готовый звук.

## Другой компьютер
1. Скачать. Проще всего — архивом, без Git: https://github.com/ionesy/game-dubbing/archive/refs/heads/main.zip
   (или кнопка **Code → Download ZIP**), распаковать в `D:\Дубляж\GitHub\game-dubbing`. Минус: обновления —
   заново качать архив. С Git обновление одной командой `git pull`:
   ```powershell
   git clone https://github.com/ionesy/game-dubbing "D:\Дубляж\GitHub\game-dubbing"
   ```
2. Скилл — в папку скиллов Claude (junction, чтобы `git pull` обновлял и скилл):
   ```powershell
   New-Item -ItemType Directory -Force "D:\Дубляж\.claude\skills" | Out-Null
   New-Item -ItemType Junction -Path "D:\Дубляж\.claude\skills\game-dubbing" -Target "D:\Дубляж\GitHub\game-dubbing\skill"
   New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\game-dubbing" -Target "D:\Дубляж\GitHub\game-dubbing\skill"
   ```
3. Скрипты — в рабочую папку игры (пути в скриптах рассчитаны на `D:\Дубляж\Crimson Desert\`):
   ```powershell
   robocopy "D:\Дубляж\GitHub\game-dubbing\scripts" "D:\Дубляж\Crimson Desert" /E
   ```
4. Окружение, модели, Wwise — по `skill\references\установка.md`. Потом в Claude Code открыть сессию
   с папкой `D:\Дубляж` — скилл подхватится сам.

## Обновить
Правки скилла на основном компьютере — в `D:\Дубляж\.claude\skills\game-dubbing\`; перед выкладкой
скопировать в `skill\` этого репозитория, `git commit`, `git push`. На другом — `git pull`.
