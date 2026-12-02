# Contributing to Command Vault

Thanks for helping. Bug reports, ideas and pull requests are all welcome, and testing on Windows, macOS and other Linux desktops is especially useful because those are the least verified parts.

## Reporting a bug

Use **Issues > New issue > Bug report**. Please include your OS and version, how you installed Command Vault (AppImage, deb, rpm, exe, from source), the Command Vault version (Settings > Updates), what you did, and what happened. If it printed an error, run `command-vault` (or `python3 main.py`) from a terminal and paste the output.

## Suggesting a feature

Use **New issue > Feature request**. Say what you're trying to do, not only what button you want. Check [ROADMAP.md](ROADMAP.md) first.

## Running it from source

Python 3.9 or newer with Tk (on Debian/Ubuntu: `sudo apt install python3-tk`).

```bash
git clone https://github.com/somore100/Comand-launcher.git
cd Comand-launcher
python3 main.py
```

Optional: `pip install pynput pystray` for global hotkeys and the tray icon.

## Running the tests

```bash
scripts/run_tests.sh        # Linux/macOS
scripts\run_tests.bat       # Windows
```

This creates a virtual environment, checks the syntax and runs `pytest`. GUI smoke tests need a display (on a headless Linux box install `xvfb`). CI (`.github/workflows/tests.yml`) runs the suite on Linux, Windows and macOS.

## Code layout

The app lives in `cmdvault/` (see the architecture diagram in the README). A few rules that keep it reliable:

- Saves must stay atomic (`data.save_data`). Don't write the data file with a plain `open(..., "w")`.
- Anything that talks to the OS scheduler, `pkexec` or `crontab` must not run on the UI thread (use `_in_background` in `app.py`).
- Be careful with anything that builds shell commands or sudoers rules (`privilege.py`, `mcp_server.py`, `execution.py`). Add a test for every new rejection or escape.
- Don't claim features in docs that don't exist, and say when something is untested on a platform.

## Pull requests

1. Open an issue first for anything big.
2. Keep each pull request to one change, with tests where it makes sense.
3. Run the test script and make sure it passes.
4. Add a line to the "Unreleased" section of [CHANGELOG.md](CHANGELOG.md).
5. By contributing you agree your work is released under the project's [MIT license](LICENSE).

## Releases

Maintainers tag a version (`vX.Y.Z`). The `build.yml` workflow builds the packages and creates the GitHub release, with the notes taken from the matching section of `CHANGELOG.md`.
