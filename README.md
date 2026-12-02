<p align="center">
  <img src="packaging/icon.png" alt="Command Vault logo" width="96" />
</p>

<h1 align="center">Command Vault</h1>

<p align="center"><b>Your frequently used terminal commands, finally organized in one desktop app.</b></p>

<p align="center">
  <a href="../../releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/somore100/Comand-launcher" /></a>
  <img alt="Platforms" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" />
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green" />
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-blue" />
</p>

Command Vault is a free, open-source desktop app for people who keep retyping the same commands. Save a command, script or program once, give it a name and a working directory, and run it with one click in a terminal window or silently in the background. It can ask you for values before each run (for example a commit message), run entries on a schedule or at login, and, if you choose, let an AI assistant run the entries you allow. Written in Python with Tkinter; your data is one JSON file on your own disk.

<p align="center">
  <img width="49%" alt="Command Vault main window" src="https://github.com/user-attachments/assets/a066ba84-a7d9-4d5c-83b8-f29367e4acf7" />
  <img width="49%" alt="Command Vault entry settings" src="https://github.com/user-attachments/assets/6190c615-2150-48ca-8af9-fc6eb32b748a" />
</p>

<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640" viewBox="0 0 1280 640">
  <rect width="1280" height="640" fill="#1e1e2e"/>
  <rect x="0" y="0" width="1280" height="8" fill="#89b4fa"/>
  <g transform="translate(96,150)">
    <polygon points="70,0 140,40 140,120 70,160 0,120 0,40" fill="#cccccc"/>
    <polygon points="0,40 70,80 70,160 0,120" fill="#333333"/>
    <polygon points="140,40 70,80 70,160 140,120" fill="#808080"/>
    <polygon points="70,50 105,70 70,90 35,70" fill="#b0c4e8"/>
    <polygon points="35,70 70,90 70,130 35,110" fill="#204478"/>
    <polygon points="105,70 70,90 70,130 105,110" fill="#3770c8"/>
  </g>
  <text x="96" y="400" font-family="DejaVu Sans, Segoe UI, Arial, sans-serif" font-size="84" font-weight="700" fill="#cdd6f4">Command Vault</text>
  <text x="96" y="470" font-family="DejaVu Sans, Segoe UI, Arial, sans-serif" font-size="36" fill="#a6adc8">Your frequently used terminal commands,</text>
  <text x="96" y="516" font-family="DejaVu Sans, Segoe UI, Arial, sans-serif" font-size="36" fill="#a6adc8">finally organized in one desktop app.</text>
  <rect x="760" y="120" width="420" height="300" rx="14" fill="#242438" stroke="#33344d" stroke-width="2"/>
  <circle cx="790" cy="150" r="7" fill="#f38ba8"/><circle cx="814" cy="150" r="7" fill="#f9e2af"/><circle cx="838" cy="150" r="7" fill="#a6e3a1"/>
  <g font-family="DejaVu Sans Mono, Consolas, monospace" font-size="24" fill="#cdd6f4">
    <text x="790" y="215" fill="#a6e3a1">▶ Project status</text>
    <text x="790" y="260">  Commit</text>
    <text x="790" y="305">  Dev server  <tspan fill="#89b4fa">● running</tspan></text>
    <text x="790" y="350">  Weekly cleanup</text>
    <text x="790" y="395" fill="#a6adc8">  Backup notes</text>
  </g>
  <text x="96" y="590" font-family="DejaVu Sans, Segoe UI, Arial, sans-serif" font-size="26" fill="#89b4fa">Free and open source · Linux · Windows · macOS</text>
</svg>


<img width="1280" height="640" alt="social-preview" src="https://github.com/user-attachments/assets/683ce794-1211-4d15-8517-ec2b7e6e56e6" />

## Why Command Vault?

- You run the same `git`, `docker`, `npm run dev` or maintenance commands every day and keep losing them in your history.
- You have a folder full of little `.sh` / `.bat` / `.py` scripts and can never remember which does what, or where it lives.
- A command only works from a certain folder, so you keep running `cd` first.
- You want something to run on a schedule or at login without learning cron or Task Scheduler.

Command Vault keeps all of that in one searchable list. It is a plain Tk app with no required dependencies beyond Python's standard library, and your data is a single readable JSON file on your own disk. Command Vault has no telemetry: the only automatic network use is the optional update check, and anything else (the feedback form, the one-time automation setup) only happens when you start it.

## Features

**Everyday use**
- **One-click launching** for shell commands, multi-line scripts, `.sh` / `.bat` / `.ps1` / `.py` files, programs and AppImages.
- **Categories and search** to keep a long list tidy.
- **Working directory per entry**, so you don't bake `cd` into your commands.
- **Terminal or silent mode.** Open a terminal window, or run in the background with live output in the built-in console. Silent runs show a running marker and can be stopped with the Stop button.
- **Input boxes.** Write `{{message}}` or `{{who:world|Who to greet?}}` in a command and Command Vault asks for the value before each run, with a live preview of the final command.
- **Pick Installed App** to add a program from your system's installed applications.
- **Custom icons**, and a choice of which terminal to use.

**Automation**
- **Schedules.** Run at one or several times a day, or repeat every N minutes or hours (optionally only between two times). It uses cron (Linux/macOS) or Task Scheduler (Windows), so it works even when Command Vault is closed. Failed scheduled runs are flagged, and "Last run" shows the output.
- **Run at startup**, for Command Vault itself and for individual entries.
- **Global hotkeys** (needs the optional `pynput`/`pystray` packages).
- **Routines.** Automate a website (record your clicks) or a Linux desktop program without writing code. Needs a one-time automation setup (Playwright).
- **Optional passwordless `sudo` per entry** (Linux/macOS), as a narrowly scoped rule instead of a stored password. Off by default.
- **AI assistants (MCP).** Optionally let an assistant such as Claude list and run only the entries you explicitly allow (`command-vault --mcp`). Nothing is exposed by default.

**Keeping your data safe**
- Atomic saves with an automatic backup, recovery from a damaged data file, and export/import of the whole vault.
- A single data folder you can move (Settings > Data Storage).

## Installation

Download the file for your system from the [latest release](../../releases/latest). Each release also has a `SHA256SUMS` file to check your download.

| Platform | File | Notes |
|---|---|---|
| Linux (any distro) | `CommandVault-x86_64.AppImage` | `chmod +x CommandVault-x86_64.AppImage`, then run it |
| Debian / Ubuntu / Pop!_OS | `command-vault_<version>_amd64.deb` | `sudo apt install ./command-vault_*_amd64.deb`, then run `command-vault` |
| Fedora / RHEL | `command-vault-<version>-1.x86_64.rpm` | `sudo dnf install ./command-vault-*.rpm` |
| Arch | `command-vault-<version>-1-x86_64.pkg.tar.zst` | `sudo pacman -U ./command-vault-*.pkg.tar.zst` |
| Windows | `CommandVault.exe` | Windows may show a SmartScreen warning because the app is not code-signed |
| macOS | `CommandVault-macOS.dmg` | Not signed or notarized: right-click > Open the first time |

The Linux builds are made on Ubuntu 22.04 and run on Ubuntu/Pop!_OS 22.04 and newer, Debian 12 and newer, and current Fedora.

**Run from source** (Python 3.9+ with Tk; on Debian/Ubuntu install `python3-tk`):

```bash
git clone https://github.com/somore100/Comand-launcher.git
cd Comand-launcher
python3 main.py
```

Optional extras for global hotkeys and the tray icon: `pip install pynput pystray`.

## Quick start

1. Open Command Vault and click **+ Add**.
2. Give the entry a name, for example `Project status`.
3. Type a command, for example `git status`.
4. Set a **Working Directory**, the folder of your project.
5. Save, select the entry, and click **Run**.

Want it to ask for a value each time? Put an input box in the command: `git commit -m "{{message}}"`. Click **+ Add Input Box** in the dialog and Command Vault will ask for the message every time you run it.

More examples are in [docs/USE_CASES.md](docs/USE_CASES.md).

## Example use cases

- **Git shortcuts:** `git status`, `git pull`, and a commit that asks you for the message.
- **Local dev servers:** start `npm run dev` or `python3 -m http.server` in the right folder with one click.
- **Maintenance:** a cleanup or backup script you run weekly, scheduled and logged.
- **Many projects:** the same command in different folders, each with its own working directory.
- **Background tools:** start a long-running program silently and stop it from the app.

Walkthroughs, with warnings for commands that change or delete files, are in [docs/USE_CASES.md](docs/USE_CASES.md).

> **Careful:** Command Vault runs whatever command you give it, with your permissions. A saved command can delete or overwrite files just like it can in a terminal. Read commands you copy from the internet, and test new ones in a harmless folder first.

## Configuration

- **Data location:** `~/.local/share/command-vault` on Linux, `%APPDATA%\CommandVault` on Windows. Change it in Settings > Data Storage.
- **Terminal:** Settings lets you pick a terminal, or give a custom command template. Auto-detect is the default.
- **Updates:** Settings > Updates checks GitHub for newer releases about once a day (you can turn it off). It only reads the release list and never downloads or installs anything by itself.
- **Back up:** Settings > Data Storage has Export Vault and Import Vault.

## Supported platforms

| Platform | Status |
|---|---|
| Linux | Developed and tested on Fedora (GNOME) and Pop!_OS. Builds for other distros are provided, but not every distro or desktop has been tried. |
| Windows | Builds are provided and the test suite runs on Windows in CI. Some features (scheduled-run status, administrator rights) have not been verified on a real Windows machine. |
| macOS | Builds are provided and CI runs the tests. Some features (login startup, administrator rights) have not been verified on a real Mac. |

If something doesn't work on your system, please [open an issue](../../issues/new/choose). That is the most useful thing you can do for the unverified parts.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for what is done, in progress and known to be unverified, and [CHANGELOG.md](CHANGELOG.md) for release notes.

## Architecture

How the pieces of Command Vault fit together (`main.py` is just the entry point; everything else lives in the `cmdvault/` package).

```mermaid
%% Generated by https://gitdiagram.com/somore100/comand-launcher
flowchart TD

subgraph group_workspace["Desktop workspace"]
  node_main["Application entry<br/>[main.py]"]
  node_app["Vault window<br/>[app.py]"]
  node_settings["Settings<br/>[settings_dialog.py]"]
end

subgraph group_entry["Entry authoring"]
  node_entrydialog["Entry editor<br/>[entry_dialog.py]"]
  node_routinedialog["Routine editor<br/>[routine_dialog.py]"]
  node_bulk["Bulk import/export<br/>[bulk.py]"]
  node_apps["Installed apps<br/>[apps.py]"]
end

subgraph group_runtime["Command runtime"]
  node_execution["Command execution<br/>[execution.py]"]
  node_privilege["Admin permissions<br/>[privilege.py]"]
  node_terminals["Terminal launch<br/>[terminals.py]"]
  node_placeholders["Input placeholders<br/>[placeholders.py]"]
  node_browser["Browser profiles<br/>[browser.py]"]
end

subgraph group_automation["Automation"]
  node_routine["Web routines<br/>[routine.py]"]
  node_scheduler["Scheduled runs<br/>[scheduling.py]"]
  node_autostart["Startup runs<br/>[autostart.py]"]
end

subgraph group_support["Platform and support"]
  node_store[("Command data<br/>[data.py]")]
  node_config["App configuration<br/>[config.py]"]
  node_hotkeys["Global shortcuts<br/>[hotkeys.py]"]
  node_runstatus["Run status log<br/>[runstatus.py]"]
  node_feedback["Feedback relay<br/>[feedback.py]"]
end

node_user(("User"))
node_os{{"Operating system"}}

node_user -->|"starts app"| node_main
node_main -->|"opens window"| node_app
node_app -->|"loads commands"| node_store
node_app -->|"edits entries"| node_entrydialog
node_app -->|"runs entry"| node_execution
node_app -->|"opens settings"| node_settings
node_app -->|"configures shortcuts"| node_hotkeys
node_entrydialog -->|"edits entry data"| node_store
node_entrydialog -->|"browses installed apps"| node_apps
node_entrydialog -->|"edits routine steps"| node_routinedialog
node_app -->|"imports or exports"| node_bulk
node_bulk -->|"reads and writes"| node_store
node_app -->|"manages schedules"| node_scheduler
node_app -->|"manages startup"| node_autostart
node_settings -->|"reads settings"| node_config
node_settings -->|"submits feedback"| node_feedback
node_settings -->|"records shortcuts"| node_hotkeys
node_execution -->|"applies permissions"| node_privilege
node_execution -->|"sets profile environment"| node_browser
node_execution -->|"launches in terminal"| node_terminals
node_execution -->|"resolves inputs"| node_placeholders
node_routine -->|"drives browser or desktop"| node_os
node_scheduler -->|"runs scheduled entry"| node_execution
node_autostart -->|"prepares entry command"| node_execution
node_app -->|"shows run history"| node_runstatus
node_app -->|"launches commands"| node_os
node_autostart -->|"registers startup"| node_os

classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneRose fill:#ffe4e6,stroke:#e11d48,stroke-width:1.5px,color:#881337
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
class node_main,node_app,node_settings,node_user toneBlue
class node_entrydialog,node_routinedialog,node_bulk,node_apps toneAmber
class node_execution,node_privilege,node_terminals,node_placeholders,node_browser toneMint
class node_routine,node_scheduler,node_autostart toneRose
class node_store,node_config,node_hotkeys,node_runstatus,node_feedback,node_os toneIndigo
```

<sub>Diagram generated on 2026-11-05 with [GitDiagram](https://gitdiagram.com/somore100/comand-launcher) from this repository's source. It is a snapshot: newer helper modules such as `scrollframe.py`, `feedback_dialog.py`, `automation_help_dialog.py` and `cvauto_source.py` (the automation helper library) are not drawn yet.</sub>

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to run the app and the tests. Testing on Windows and macOS, and on other Linux desktops, is especially valuable.

## Running the tests locally

```bash
scripts/run_tests.sh          # Linux/macOS: creates .venv-test once, syntax check, then pytest
scripts/run_tests.sh -k mcp   # extra arguments go to pytest
```

On Windows run `scripts\run_tests.bat`. GUI smoke tests need a display; on a headless Linux box install `xvfb` and the script uses it automatically.

## Building it yourself

Builds are automated with GitHub Actions ([`.github/workflows/build.yml`](.github/workflows/build.yml)) on every version tag (`vX.Y.Z`) or manual run.

**Linux:**
```bash
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name CommandVault --icon packaging/icon.ico main.py
# then wrap the dist/CommandVault folder into an AppImage using appimagetool + packaging/command-vault.desktop
```

**Windows:**
```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name CommandVault --icon packaging/icon.ico main.py
```

## License

MIT, see [LICENSE](LICENSE).
