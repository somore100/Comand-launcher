# Changelog

All notable changes to Command Vault are documented here. Format loosely follows [Keep a Changelog](https://keepachangelog.com/).

## 1.9.1 - 2026-12-27

### Fixed

* "Browse" buttons and some pop-up messages in the Edit and Settings windows could open behind that window, leaving the app looking frozen.

## 1.9.0 - 2026-12-26

### Added

* Local API (`command-vault --api`): other programs on the same computer can list and run entries over HTTP. Off until started, 127.0.0.1 only, secret token required, web pages refused, and only entries ticked "Let other programs run this entry" (never ones needing administrator rights).
* `command-vault --run NAME` and `--list`: run a saved entry from a script, a terminal or another program. Input boxes are filled with `--set name=value`, output and exit code come back to the caller, and values are checked so they can't inject shell syntax (`--raw` to override).

## 1.8.6 - 2026-12-20

### Added

* Settings > About: the version, how this copy is running, what the app is, and a link to the project page.

### Fixed

* The Fedora/RHEL `.rpm` could not be installed next to other apps built with PyInstaller (a "file conflicts" error on `/usr/lib/.build-id/...`). The package no longer contains build-id links, and the release build fails if it ever does again.

## 1.8.5 - 2026-12-18

### Added

* Background services: Silent entries now run detached, so they keep running when you close Command Vault. Output goes to the entry's log (shown live in the console and in "Last run"), the exit code is recorded, Stop ends the job (and force-stops it after 5 seconds if it ignores the request), and after a restart Command Vault finds jobs still running and shows them as `● running`. Starting an entry that is already running is refused instead of starting a second copy. Linux and macOS; Windows keeps the old behaviour.
* Richer input boxes: besides text, a box can be a dropdown (`{{mode:night|Mode|choice:night,day}}`), a checkbox that adds a flag (`{{dry:|Dry run|check:--dry-run}}`) or a file/folder picker (`|file`, `|folder`), so an entry can become a small form for a command. "+ Add Input Box" has a new "Kind of box" field, and AI assistants see and are held to the choices.

## 1.8.4 - 2026-12-15

### Added

* Built-in self-test: `command-vault --selftest` (or Settings > Run self-test) checks in a throw-away folder that saving, recovery, silent runs, Stop, scripts, shortcuts, the main window and your terminal really work. It also runs against the packaged Linux build during releases.
* "Shortcut" button (Linux): turns an entry into its own app-menu shortcut (`.desktop` file) that works without Command Vault open. Click it again to update or remove the shortcut. Entries with input boxes, routines and passwordless-sudo entries can't be turned into shortcuts.

### Fixed

* Settings > Import Vault crashed partway (after saving the imported vault) if the old vault had an entry with a passwordless sudo rule.

## 1.8.3 - 2026-12-08

### Fixed

* Open in Terminal could say "Opened in terminal" when no window appeared. In the installed (PyInstaller) builds, programs Command Vault starts inherited its own bundled-library path and could crash or fail silently; children now get your original library path. The console also now shows which terminal was used and what it returned, and a terminal killed by a signal counts as failed so the next one is tried.

* A vault file (or an imported one) with a wrong-typed or null field, such as a null category, could stop Command Vault from starting. Bad fields now fall back to their defaults.
* A damaged settings file (`config.json`) no longer silently forgets a custom data folder: the bad file is kept, the data folder is recovered from it when possible, and you are told.
* If the data folder is missing (for example an unplugged drive), Command Vault asks instead of quietly showing an empty vault and creating a new folder. You can start with the default folder for that session only, or quit.
* "Only between" schedule windows no longer run outside the window: cron lines are now generated for the exact run times (the old lines were rounded to whole hours). The end time is included.
* Removing one entry's schedule can no longer remove another entry whose id starts the same; a failed crontab write when switching a schedule off is now reported; invalid weekday values no longer cause an error.
* AI assistants (MCP): a timeout now kills the whole process group, output kept in memory is capped however much a command prints, values with `..` segments, a leading `/` or backslashes are rejected, a doubled-quote trick can no longer bypass the "spaces only inside quotes" check, and entries that call `sudo`/`pkexec`/`doas` are never exposed.
* Deleting an entry (or turning off "Don't ask") while its passwordless sudo rule is still being installed no longer leaves an orphaned rule: it is removed again as soon as the install finishes.

## 1.8.2 - 2026-11-28

### Changed

* The Linux builds (AppImage, `.deb`, `.rpm`, Arch) are now an unpacked folder instead of a single self-extracting file, so Command Vault opens much faster, especially on busy or older machines (the single file had to unpack about 35 MB into /tmp on every launch). The packages install to `/opt/command-vault` with the `command-vault` command linked into `/usr/bin`.

### Fixed

* A change that couldn't be saved (read-only or missing data folder, full disk) used to vanish silently on restart. Command Vault now says so and doesn't apply the schedule/autostart/admin steps for a change it couldn't save.
* A Silent-mode job whose output contained a byte that isn't valid text could hang forever with "running". Output is now decoded leniently and always drained.
* Two quick launches could both start and one would overwrite the other's saved changes. The single-instance lock is now taken before anything loads, and the second launch hands over to the first and exits.
* Open in Terminal: a command that fails quickly is no longer run a second time in another terminal, and starting a terminal no longer freezes the window.
* "Open in Terminal" could report "Opened in terminal" while no window appeared. Command Vault now skips terminals that aren't installed, tries your desktop's own terminal first (Ptyxis, GNOME Console or gnome-terminal on GNOME; Konsole on KDE), and if a terminal exits with an error straight away it shows that error in the console and tries the next one.

## 1.8.1 - 2026-11-21

### Added

* A "Stop" button and a "running" marker for entries run in Silent mode. Command Vault now tracks background runs, shows `● running` next to the entry's name, ends the whole process group when you click Stop (or delete the entry), and logs the exit code when a run finishes.

### Fixed

* The Linux packages (`.deb`, `.rpm`, Arch and AppImage) refused to start on Ubuntu 24.04 and Pop!_OS 24.04 ("GLIBC_2.42 not found") because they were built on a too-new runner. They are now built on Ubuntu 22.04.
* The window no longer freezes while the system password prompt (pkexec), `crontab` or Task Scheduler work. Installing or removing a passwordless rule and registering a schedule now run in the background, and schedule changes are serialized so two quick edits can't overwrite each other's crontab lines.

## 1.8.0 - 2026-11-20

### Added

* Flexible schedules: an entry can run at several times a day (`08:00, 13:30, 18:00`) or repeat every N minutes/hours, optionally only between two times of day (e.g. every 30 minutes from 08:00 to 18:00). The smallest step is one minute (cron and Task Scheduler can't do seconds), and intervals must divide evenly (1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30 minutes; 1, 2, 3, 4, 6, 8, 12, 24 hours). On Windows the weekday boxes apply to fixed times only. The list shows e.g. `every 30 min 08:00-18:00`.
* `scripts/mcp_check.py` and a test that talk to the MCP server over stdio like an AI assistant would, using a throw-away vault.
* MCP server for AI assistants: `command-vault --mcp` runs a headless Model Context Protocol server over stdio (works from source, the AppImage and the packaged builds). An assistant can list the entries you allowed, run them (no window; exit code and output returned) and read a scheduled entry's last result. Nothing is exposed by default: tick "AI assistants" in an entry's Edit dialog to allow it. It cannot create, edit or delete anything, entries with administrator rights are never exposed, input values for `{{placeholders}}` are rejected if they contain shell syntax, and every AI run is logged to `mcp-log.txt`. Settings has a copyable config snippet for the assistant.
* macOS startup: "Run when the computer starts" now works on macOS for Command Vault itself and for individual entries (per-user LaunchAgents in `~/Library/LaunchAgents`).
* "+ Add many" can now set "Run at startup", a daily schedule time and administrator rights for the whole batch (admin approvals are asked per entry).
* Tests: GUI smoke tests that build every dialog against a real Tk (skipped without a display), and a GitHub Actions workflow (`tests.yml`) that runs the whole suite on Linux (under Xvfb), Windows and macOS.
* Automation helpers for scripts (`cvauto`): a small library Command Vault writes and keeps up to date so any Python script can drive a website (`cvauto.web()`: goto/click/fill/press/wait_text with alternatives and retries) or a desktop program (`cvauto.app`: launch, wait_window, focus, keys, type_text) on Linux (xdotool/X11), Windows (PowerShell) and macOS (osascript). The routine editor's generated scripts now use the same library. A new "\u24D8 Automation" button in the Edit Entry dialog explains it with copyable examples, the library folder and the Python to use.
* Program entries now match the OS: "AppImage / program" on Linux (also `.desktop` files), "App (.app)" on macOS (launched with `open`, picker scans /Applications) and "Program (.exe)" on Windows (`.exe`, `.lnk`, `.bat`). Existing AppImage entries keep working; only real `.AppImage` files get the extract-and-run startup treatment.
* README: architecture diagram (GitDiagram, generated 2026-11-05).
* Edit Entry dialog reorganized: Startup, Schedule, Stay logged in (browser profile), Administrator rights and Launch shortcut are collapsible sections that show their current state in the header, so the dialog is much shorter by default. The browser profile option now explains itself (a private folder where a bot's browser keeps its logins).
* Routines: a no-code way to automate a website or a Linux desktop program. A new "Web routine (no code)" entry type with a step editor (open a page, click a button or link, type into a box, press a key, wait for text, wait N seconds), reorder/duplicate/delete, and a per-step "If this fails" choice (stop and report with a screenshot, skip, or retry), an optional alternative to try when the first target isn't found, and a per-step time limit. One button sets up a private Playwright + Chromium environment in Command Vault's own folder; "Test run" shows the browser and its output so you can log in once (the entry's persistent browser profile keeps you logged in; no password goes in a routine). A "Record" button watches what you click and type in a real browser and turns it into steps (password boxes are skipped), and ready-made templates (including an Aternos-style server start and an "Open Firefox" one) give you a starting point. Desktop-program routines (start a program, wait for or focus a window, press keys, type text) use `xdotool` on X11. Routines are turned into an ordinary script, so Run, autostart and schedules work unchanged (scheduled/boot runs are headless).
* Leave Feedback (Settings -> Feedback). A form with report type, optional name, title and description, plus an opt-in "Include my computer specifications" checkbox that shows exactly what will be sent (OS, architecture, CPU, GPU, RAM, app version; no username, hostname or serials). Sent through a small relay you own (`examples/feedback_relay.gs`, a Google Apps Script that emails the support address, so no mail password is ever in the app), or, if no relay is configured or it fails, by opening the user's own email app with the report filled in. Subject format: `[Command Vault] [BUG] title`. Reusable: `cmdvault/feedback.py` + `feedback_dialog.py`.
* Administrator rights for entries that use `sudo` (Linux and macOS). A new "Administrator rights" option in the Edit Entry dialog: **Off** (default), **Ask for the password each run** (sudo's own prompt in a terminal; a small zenity/kdialog/macOS dialog for silent runs), or **Don't ask**. "Don't ask" never stores a password: when you save, your system's own password prompt (pkexec / macOS admin dialog) installs a sudoers rule in `/etc/sudoers.d/` that allows only the exact `sudo` commands written in the entry, or inside the script it points at, and runs then use `sudo -n` so a missing rule fails instead of hanging. The rule is validated with `visudo` before it is installed, refreshed only when the commands change, and removed when you switch the option off or delete the entry. Refused on purpose: wildcards/quotes/`$` in sudo arguments, `{{placeholders}}`, and commands or files your own user can modify (that would hand root to anything running as you). Works for scheduled and boot runs. On Windows (untested) "Ask" shows a UAC prompt each run and "Don't ask" registers a highest-privileges scheduled task after one approval. Untested on real Fedora/Pop!_OS/macOS.

## v1.7.0 — 2026-10-27

### Added

* "+ Add many": paste one command or script path per line to create several entries at once, with a live preview. Names come from the file name, or the parent folder name when several lines share a file name (e.g. `alpha/run.sh`, `beta/run.sh`); `Name :: command` or a tab sets a name explicitly. Category and run mode apply to the whole batch, and each entry can optionally run in its own script's folder.
* Failed scheduled runs are no longer silent. Scheduled runs now capture the entry's output and exit code. A nonzero exit shows a red ⚠ next to the entry's schedule time, is reported in the console (including failures that happened while Command Vault was closed, on next launch), and the new "Last run" button shows the exit code, time and the last 64 KB of output. The Windows version of this wrapper is untested.
* Persistent browser profile for browser-automation bots. A new per-entry option in the Edit Entry dialog gives a Playwright/Selenium script a profile folder that survives between runs, so it stays logged in instead of starting fresh each time. The folder's path is passed to the script in the `COMMAND_VAULT_BROWSER_PROFILE` environment variable, for the Run button (both modes), autostart, and scheduled runs. Leave the folder blank for an automatic per-entry one (outside the vault folder, so it isn't part of Export Vault), or pick your own; Reset deletes it, and deleting an entry offers to remove its automatic profile. A starter script is in `examples/playwright_bot.py`.
* Per-entry scheduling. Each entry can now be set to "Run on a schedule" — daily, or on chosen weekdays, at a specific 24h time — from the Edit Entry dialog. Registered with the OS scheduler (a per-entry `cron` line on Linux/macOS, a Task Scheduler task on Windows) rather than an in-app timer, so it fires even if Command Vault isn't open. The cron path only ever touches the single line it owns in your crontab (tagged with a per-entry marker comment) — everything else already in your crontab is read and written back untouched. Scheduled runs always execute silently in the background, regardless of the entry's Run Mode (there's no terminal to attach at an unattended run). The entry list shows a "Sched" column with the configured time when a schedule is active.
* Single-instance lock. A second launch (from autostart, a global hotkey, or just double-clicking the icon again) now asks the already-running instance to raise its window and exits, instead of starting a competing process that could double-register hotkeys or race on `commands.json`. Backed by an OS-level exclusive file lock (not a fixed port), so it can't silently fail open if something else happens to be using a particular port; the "raise window" signal itself goes over an OS-assigned ephemeral port and requires a per-run token written to a user-only (`0600`) lock file, so another local process — or another user on a shared machine — can't trigger it.
* Unit tests (`tests/test_main.py`, run with `pytest`) covering the data layer (normalize/load/save, atomic writes, `.bak` recovery), `resolve_exec_command`, placeholder extraction/filling, update-check version parsing, and the single-instance lock.
* macOS build workflow (`.github/workflows/build-macos.yml`), producing `.dmg`s for both Apple Silicon and Intel. Unsigned/not notarized for now, so Gatekeeper needs a first-run workaround -- documented in the README.
* Corrupted `commands.json` recovery. A malformed data file (partial write from a crash, bad manual edit, disk issue) no longer prevents the app from starting. It's quarantined as `commands.json.corrupted-<timestamp>`, the app warns you, and it now recovers from the automatic `commands.json.bak` (see below) instead of starting empty, if a usable backup exists.
* Atomic, backed-up saves. Every save now writes to a temp file and `os.replace()`s it into place, so a crash or power loss mid-write can no longer corrupt `commands.json` in the first place (previously the exact scenario the recovery above exists to handle). Each save also rolls the previous file to `commands.json.bak` first, which the recovery path above now uses.
* Export / Import vault. Settings → Data Storage now has "Export Vault..." and "Import Vault..." — cheap insurance before big edits or moving to a new machine. Import confirms before replacing anything, automatically backs up your current vault first, and re-registers hotkeys/autostart entries from the imported file on this machine.
* Auto-update check. Settings → Updates shows your current version and a "Check for Updates" button; by default the app also checks automatically about once a day and lets you know if a newer release is out. Can be turned off from the same section.

### Changed

* Internal: split the ~3,200-line `main.py` into a `cmdvault/` package (data layer, autostart, scheduling, single-instance lock, update check, terminals, placeholders, entry/settings dialogs, hotkeys/tray, main window). `main.py` is now just the entry point; behavior is unchanged. Tests now import and patch the individual modules.
* Replaced the placeholder padlock icon with the real Command Vault logo across `packaging/icon.png` / `icon.ico` / `icon.icns`, the system tray icon, and the app's own titlebar icon.

### Fixed

* Importing a vault now re-registers schedules (not just startup entries) with the OS, clears the startup/schedule registrations of the vault it replaces so removed entries stop running, and offers to re-approve imported "don't ask" administrator entries on this computer.
* Dialogs are now resizable (wider and taller, never smaller than their content needs or 320 px tall) and the main fields stretch with them.
* Dialogs opening too narrow, which cut off the right-hand side of fields and buttons (the scrolling area now takes the width of its content).
* UI no longer overflows small screens. The Edit Entry and Settings dialogs now scroll, with their Save/Cancel/Close buttons pinned at the bottom and the height capped to the screen; "Add many" caps its size and keeps its buttons visible. On the main window, "+ Add" / "+ Add many" are no longer clipped in a narrow window (the search box shrinks instead), the list's scrollbar stays visible, and list columns can shrink. Escape closes these dialogs.
* App-level "run on startup" doing nothing on the AppImage build. Autostart was launching the AppImage directly from the `.desktop` file's `Exec=` line, which has to FUSE-mount itself right as the desktop session starts — a well-known race against DBus/`XDG_RUNTIME_DIR` not being up yet. Autostart now runs through a wrapper script that uses `--appimage-extract-and-run` (sidesteps FUSE for that one launch), defensively re-applies the executable bit, and adds a short startup delay that isn't GNOME-specific. Applied to both the app-level autostart and per-entry AppImage-type autostart entries.
* Entries launched via "Run" inheriting Command Vault's own `APPIMAGE`/`APPDIR`/`ARGV0`/`OWD` environment variables when Command Vault itself is running as an AppImage. A launched script or app that happens to also check `APPIMAGE` would see it pointing at Command Vault's own binary, only when launched via Command Vault's Run button — not when run standalone. Those AppImage-runtime variables are now stripped from the environment of anything Command Vault launches.

## v1.5.0 — 2026-08-26

README polish (badges, screenshots, reorganized build instructions, Contributing section) — no functional/`main.py` changes from v1.4.0.

## v1.4.0 — 2026-08-25

The first release with the full accumulated feature set: categories and custom icons, multiline commands, `.sh`/`.bat`/`.ps1`/`.py`/AppImage auto-detection, terminal vs. silent run mode with a live console log panel, templated `{{name}}` commands, "Run All", app-level and per-entry autostart, global hotkeys (app-level and per-entry, with conflict detection and a system tray icon), a custom terminal picker, configurable data storage with migration, and "Pick Installed App". See `README.md` for the full current feature list.

## v1.0.0 – v1.3.1

These tags exist in the repository but all point at the same initial commit — a development-environment mixup meant every "replace this file" edit across several early sessions landed in the parent folder instead of the actual repo, so nothing from that period was ever actually committed. Nothing was lost (the real work carried forward and shipped in v1.4.0); listed here only so the gap in tagged history doesn't look like a mistake in this file.
