# Device test: todo laptop app

Instructions for a Claude agent running on a Mac, Windows PC or Linux machine.
Goal: prove the packaged app installs, starts and works on **this** machine, then
report the results. You are testing, not developing.

## Rules

- Do not edit any app file (Python, Vue, scripts). If something fails, record the
  exact output and keep going with the next step where possible.
- Do not touch the user's real app data. Every automated step below uses a
  throwaway data folder (`TODO_DATA_DIR`) and port 8100.
- Installing `uv` changes the user's shell profile. Ask the user before installing
  it. Install nothing else.
- Stop only the server processes you start, by their process id.
- Do not delete anything outside the temporary folders you create.
- Finish with the report described at the end, even if steps failed.

## 0. Get the app

The user gives you `todo-app.zip`. Unzip it into a fresh folder:

```bash
# Mac / Linux
mkdir -p ~/todo-test && cd ~/todo-test && unzip -o /path/to/todo-app.zip
cd ~/todo-test/todo
```

```powershell
# Windows (PowerShell)
New-Item -ItemType Directory -Force $HOME\todo-test | Out-Null
Expand-Archive -Force C:\path\to\todo-app.zip $HOME\todo-test
cd $HOME\todo-test\todo
```

If there is no zip but you have the git repo, build it: `./package.sh` (needs
Node 22.12+ and npm) then use `build/todo-app.zip`.

Expected layout: `start.command`, `start.bat`, `backend/`, `web/dist/`, `tui/`.
Confirm there is **no** `.env`, `*.sqlite3` or `.venv` anywhere in it:

```bash
find . -name '.env' -o -name '*.sqlite3' -o -name '.venv'   # must print nothing
```

Record: OS name and version, CPU (`uname -m` or `$env:PROCESSOR_ARCHITECTURE`),
free disk space.

## 1. Compatibility check

```bash
bash start.command --check        # Mac / Linux
```
```powershell
cmd /c start.bat --check          # Windows (press a key at the pause)
```

Expected: a list of `ok` / `note` / `STOP` lines, then
`This computer can run the app.` and exit code 0.
Record the full output. If any `STOP` appears, report it and stop the test there,
unless the STOP is only about `uv` (go to step 2).

## 2. uv

Check: `uv --version`.

If missing: ask the user "May I install uv with its official installer?
It adds uv to ~/.local/bin and edits your shell profile." Only with a yes:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # Mac / Linux
```
```powershell
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
```

Then make it visible in your shell (`export PATH="$HOME/.local/bin:$PATH"`, or on
Windows `$env:Path = "$HOME\.local\bin;$env:Path"`) and re-run step 1. Record the
uv version.

## 3. First start (throwaway data)

Start in the background, with a fresh data folder:

```bash
export TODO_DATA_DIR="$(mktemp -d)/todo-data"
bash start.command --port 8100 --no-browser > /tmp/todo-serve.log 2>&1 &
echo $! > /tmp/todo-serve.pid
```
```powershell
$env:TODO_DATA_DIR = "$env:TEMP\todo-test-data"
$p = Start-Process cmd -ArgumentList '/c','start.bat','--port','8100','--no-browser' `
     -RedirectStandardOutput "$env:TEMP\todo-serve.log" -PassThru -NoNewWindow
$p.Id
```

The first start downloads Python and packages (about 200 MB). Wait up to
3 minutes, polling `http://127.0.0.1:8100/api/v1/workspaces` every 3 seconds.
Expected: HTTP 200 with body `[]`. Record how long it took and the log lines
`todo is running: …` and `Data: …` (Data must be inside `TODO_DATA_DIR`).

## 4. API smoke test

Base URL `http://127.0.0.1:8100/api/v1`. Use curl (Windows: `curl.exe`).

1. `POST /workspaces` `{"label":"Device test"}` → 201, note `id` as W.
2. `POST /todos` `{"workspace_id":W,"label":"One-off","urgency":3,"due":"<today>"}` → 201, note id A.
3. `POST /todos` `{"workspace_id":W,"label":"Daily","recurrence":"1d","due":"<today>"}` → 201, note id R.
4. `POST /todos/A/toggle` → 200, `done` is `true`.
5. `POST /todos/R/toggle` → 200, `done` stays `false`, `due` moved to tomorrow.
6. `PATCH /todos/A` `{"notes":"hello"}` → 200, notes `hello`.
7. `GET /workspaces/W/todos` → 200, both todos present.
8. `GET /` (the web page) → 200, HTML containing `<div id="app">`.
9. Request with a foreign Host header:
   `curl -s -o /dev/null -w '%{http_code}' -H 'Host: evil.example' http://127.0.0.1:8100/api/v1/workspaces`
   → `400`.
10. From another machine on the network (or using the machine's LAN IP), port 8100
    must **not** answer. The app listens on 127.0.0.1 only.

Record pass/fail per step with the actual status code on failure.

## 5. Restart and data persistence

1. Run the start command again with the same `TODO_DATA_DIR` and port while the
   first one is running. Expected: prints `Already running: http://localhost:8100`
   and exits.
2. Stop the first server by its pid (Mac/Linux: `kill $(cat /tmp/todo-serve.pid)`;
   Windows: `Stop-Process -Id <pid>` and also any `python`/`uv` child it left,
   found with `Get-CimInstance Win32_Process | ? ParentProcessId -eq <pid>`).
3. Start it again (step 3 command). It should be up in a few seconds this time.
4. `GET /workspaces` must still list "Device test". Record the second start time.

## 6. Browser test (with the user)

Ask the user to open `http://127.0.0.1:8100/` in their normal browser
(Mac: Safari, and Chrome if installed; Windows: Edge and Chrome). If you have
browser tools, you may drive the browser yourself instead. Check:

1. Page loads; the status bar shows the address you opened (`127.0.0.1:8100`).
2. Shortcut labels read `⌘K` on Mac, `Ctrl+K` on Windows/Linux.
3. `⌘K` / `Ctrl+K` opens quick search.
4. Create a workspace and a todo from the UI; reload; they are still there.
5. Open a todo's details, click the label field once, type `abc`: the old text is
   **replaced**, not appended (this was a Safari bug).
6. The urgency dropdown in the list view looks like the rest of the UI (no grey
   system box).
7. Board view: drag a card to another column; reload; it stayed there.
8. Ticking the "Daily" recurring todo keeps it visible with today marked done
   (this is intended).
9. Also on a phone or tablet only if the user wants; expect it not to be reachable
   (localhost only). That is by design.

Record pass/fail per item, with browser name and version.

## 7. Terminal app (optional)

With the server still on 8100:

```bash
cd tui
TODO_API_URL=http://127.0.0.1:8100/api/v1 uv run --frozen tui.py
```

Expected: the terminal UI opens and lists the "Device test" workspace. Quit with
`q`. If you cannot drive an interactive terminal, ask the user to run it and tell
you what they see.

## 8. Real start (only if the user agrees)

Stop the test server. Ask the user whether to try the real double-click flow.
If yes: unset `TODO_DATA_DIR`, and have the user double-click `start.command`
(Mac: if macOS blocks it, right-click → Open, or run `xattr -d com.apple.quarantine start.command`)
or `start.bat` (Windows: SmartScreen may need "More info → Run anyway").
Expected: a terminal window opens, the browser opens at `http://localhost:8000`.
Record any security prompt the OS showed and what the user had to click.

## 9. Clean up

- Stop every server you started, by pid. Confirm port 8100 is free.
- Delete the throwaway `TODO_DATA_DIR` folder and `~/todo-test` (ask first if the
  user wants to keep it).
- Leave uv installed unless the user asks to remove it.

## Report

Reply to the user with:

```
Machine: <OS + version>, <CPU>, <free disk>
uv: <version, preinstalled or installed now>
1 check: PASS/FAIL  <STOP / note lines if any>
3 first start: PASS/FAIL  <seconds>
4 API: <n>/10 pass  <failed steps with status codes>
5 restart/persistence: PASS/FAIL  <second start seconds>
6 browser: <browser+version>: <n>/8 pass  <failures>
7 TUI: PASS/FAIL/SKIPPED
8 real start: PASS/FAIL/SKIPPED  <OS prompts seen>
Problems: <exact error output for each failure>
```

Keep exact error text; do not paraphrase errors.
