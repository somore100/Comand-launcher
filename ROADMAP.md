# Command Vault roadmap

Ordered work list. Update as items ship.

## Done
- UI fits small screens (scrollable dialogs, pinned buttons, main window top bar/columns) - 1.7.0
- 1.7.0 released (AppImage, exe, macOS dmg)
- 1.9.0: local API for other programs, --run and --list command line
- 1.8.6: About box; the .rpm no longer conflicts with other PyInstaller apps
- 1.8.5: background services that survive closing the app, dropdown/checkbox/file input boxes
- 1.8.4: built-in self-test (--selftest / Settings), standalone app-menu shortcuts (Linux), Import Vault crash fix
- 1.8.3: sturdier loading of damaged vault/settings files, exact schedule windows, safer AI-assistant (MCP) limits, terminal launch fixes for the installed builds
- 1.8.2: faster-starting Linux builds (unpacked folder); fixes for lost saves, Silent-run hangs, double launches and the terminal launch
- 1.8.1: Linux packages built on Ubuntu 22.04 (fixes start-up on Ubuntu/Pop!_OS 24.04); Stop button and running marker; no window freezes
- 1.8.0: schedules with several times a day or repeat intervals; MCP server; audit fixes
- Optional administrator rights for `sudo` entries on Linux/macOS (off / ask / remember via exact sudoers rule)

## Built, waiting for your testing (batch 2)
- Collapsible sections in Edit Entry; routine editor (website + Linux desktop program), recorder, templates; Windows admin rights; Leave Feedback; builds (.deb/.rpm/Arch, Node 24 actions).

## Next
1. **Builds** (commit the pending `build.yml`): .deb / .rpm / Arch packages, Intel macOS on `macos-15-intel`, bump actions off Node 20. Check packages on a real Fedora.
2. **Windows admin rights**: "ask" = elevated launch (UAC); "remember" = Task Scheduler task with highest privileges, created once with one UAC approval.
3. **Record bot** (steps editor shipped in Unreleased; remaining: a recorder that turns clicks into steps, desktop-app steps): record a website routine with `playwright codegen` + the entry's persistent browser profile, run headless on schedule/boot (e.g. start an Aternos server). Verify codegen + persistent profile on Fedora/Pop!_OS first. Caveats: captchas/2FA, site terms of service, Aternos start queue / "are you still there" confirmations, headless detection.
4. **Starter template** for new bot entries.
5. **App interactions** (new): after launching an app, run steps inside it, e.g. open Firefox and restore the previous session with one click.
   - Firefox specifically: better done through its own settings than clicks (a per-entry profile with `browser.startup.page = 3` in `user.js`, or `firefox -P <profile>`); Ctrl+Shift+T only reopens the last closed window.
   - Generic version: an ordered "after launch" step list (wait N seconds / wait for a window, send keys, click). Needs `xdotool` on X11; native Wayland blocks synthetic input (would need `ydotool`/portals) - decide support level first. Windows could use PowerShell/AutoHotkey, macOS `osascript`.
   - Earlier a step-list editor was rejected for web bots, but for native apps it is the simplest option.

6. **MCP server** (built, waiting for testing): `command-vault --mcp` over stdio so AI assistants (Claude, etc.) can list entries, read the last run result and run entries the user has explicitly marked "AI may run". Details in the discussion: per-entry opt-in flag (default off), placeholders become tool arguments, admin-rights entries excluded unless approved, run output returned, no create/edit/delete tools in v1.

## Known gaps / unverified
- Windows scheduled-run status wrapper and Task Scheduler paths never run on real Windows.
- Cron/terminal/tray/hotkeys only unit-tested in a sandbox; admin-rights install (pkexec) not yet tried on real machines.
- "+ Add many" still doesn't set hotkey or browser profile.
- macOS builds unsigned/not notarized; macOS startup (LaunchAgents) is new and untested on a real Mac.
- Two overlapping runs of one browser-profile entry fail on the profile lock.
