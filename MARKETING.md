# Launch drafts

Drafts to adapt and post yourself. **Nothing here has been posted.** Before posting anywhere:

- Read that community's current self-promotion rules. Several of these places limit or ban promotion from new accounts, require a mod-approved flair, or want you to take part in the community first.
- Post each one on a different day and don't paste the same text everywhere.
- Be there for the first hours to answer questions. Be honest about the limits (listed below). Don't ask friends to upvote.
- Use a real screenshot or GIF (see `docs/DEMO_STORYBOARD.md`). Replace the bracketed parts. Don't add numbers (stars, users, downloads) unless they are true on the day.

## Facts you can safely state

- Free and open source (MIT), Python + Tkinter, no required dependencies beyond Python's standard library and Tk.
- Saves commands, scripts and programs; runs them in a terminal or silently; working directory per entry; categories and search.
- Input boxes (`{{name:default|Question}}`) asked before each run, with a preview of the final command.
- Schedules through cron / Task Scheduler (several times a day or every N minutes/hours), run at login, global hotkeys (optional packages).
- Optional MCP server so an AI assistant can run only the entries you mark as allowed. Off by default.
- Builds: AppImage, .deb, .rpm, Arch package, Windows .exe, macOS .dmg.

## Limits to admit

- Windows and macOS builds exist and CI runs the tests there, but some features were not verified on real machines.
- The Windows exe and macOS app are not code-signed or notarized.
- It's a small hobby project, not a replacement for a full task runner like `make` or `just`.

---

## r/opensource

**Title:** Command Vault: a small open-source desktop app to organize and run the commands you keep retyping

I kept losing long commands in my shell history and had a folder of little scripts I could never remember. So I built Command Vault: you save a command, script or program once, give it a name and a working directory, and run it with one click, in a terminal or silently in the background.

It also asks for values before a run (`git commit -m "{{message}}"` shows a prompt), can run things on a schedule through cron / Task Scheduler, and has an optional MCP server so an AI assistant can run only the entries you allow.

MIT licensed, Python + Tkinter. Builds for Linux (AppImage, deb, rpm, Arch), Windows and macOS. Windows/macOS are less tested than Linux, so bug reports from there are especially welcome.

Repo: https://github.com/somore100/Comand-launcher

Feedback on what's missing or confusing would help a lot.

## r/Python

**Title:** I built a command launcher/manager with Tkinter and nothing but the standard library

Command Vault is a desktop app for saving and running terminal commands, scripts and programs. The interesting bits from a Python point of view:

- Pure standard library + Tkinter for the core (pynput/pystray are optional, for hotkeys and the tray icon).
- Scheduling is done by writing real cron lines / Task Scheduler tasks instead of running an in-app timer, so jobs run when the app is closed.
- A small MCP (Model Context Protocol) server over stdio, with strict input checking, so an assistant can run only entries you opted in.
- Packaged with PyInstaller into an AppImage/deb/rpm/exe/dmg through GitHub Actions; the test suite runs on Linux, Windows and macOS.

Source and releases: https://github.com/somore100/Comand-launcher. Happy to talk about the Tkinter parts (scrollable dialogs on small screens were a pain) or the packaging.

## r/linux

**Title:** Command Vault: GUI to keep your commonly used commands/scripts in one place (AppImage, deb, rpm, Arch package)

A small GUI launcher for people who live in the terminal but are tired of retyping things. Save a command with its working directory, run it in your terminal of choice or in the background, set it to run on a schedule (it writes a normal crontab line) or at login.

Terminal detection covers Ptyxis, GNOME Console, gnome-terminal, Konsole, Xfce Terminal, Alacritty, kitty, foot, WezTerm and others, or you can give a custom template. Optional per-entry passwordless sudo is done with an exact sudoers rule validated by `visudo` (off by default, with a warning).

Developed on Fedora and Pop!_OS. Not tried on every distro or desktop, so tell me what breaks.

https://github.com/somore100/Comand-launcher

## Hacker News (Show HN)

**Title:** Show HN: Command Vault, a desktop app to organize and run your frequent commands

**Text:**

I keep a lot of small commands and scripts that I run daily, and I got tired of searching shell history and cd-ing into the right folder. Command Vault is a small desktop app (Python/Tkinter, MIT) where you save a command with a name and working directory and run it with a click, in a terminal or in the background.

Things I found useful: input boxes before a run (`{{message}}` becomes a prompt), schedules that use real cron/Task Scheduler entries, and an optional MCP server so an AI assistant can run only the entries you opt in.

It's a hobby project. Linux is the best tested; Windows and macOS builds exist but some features are unverified. No account and no telemetry; the only automatic network call is an optional check of GitHub's release list (the feedback form and automation setup only run when you start them).

Source and downloads: https://github.com/somore100/Comand-launcher. I'd like to hear what would make it useful to you.

*(Show HN etiquette: people must be able to try it without signing up, post when you can answer comments, no asking for upvotes.)*

## Product Hunt

**Name:** Command Vault

**Tagline (60 chars max):** Save, organize and run your terminal commands

**Description:** Command Vault is a free, open-source desktop app for the commands and scripts you run over and over. Save each one with a name and a working directory, then run it with one click in a terminal or silently in the background. Add input boxes for values you type each time, schedule runs with cron or Task Scheduler, and optionally let an AI assistant run only the entries you allow. Linux, Windows and macOS.

**First comment (maker):** I built this because I was tired of digging through shell history. It's a hobby project and Linux is best tested, so I'd love bug reports from Windows and macOS users.

## AlternativeTo

**Name:** Command Vault. **License:** Free, Open Source (MIT). **Platforms:** Linux, Windows, Mac. **Website:** https://github.com/somore100/Comand-launcher

**Description:** A desktop command manager. Save terminal commands, scripts and programs with a name, category and working directory; run them in a terminal or in the background; ask for values before running; schedule runs; run at startup. Optional MCP server for AI assistants.

**Tags:** command launcher, command manager, script manager, terminal, productivity, automation, developer tools.

**Say it is an alternative to** only tools it really resembles in some way, for example shell aliases or script launchers, and be honest in the description that it is a small project.

## Short social post

> Built a small open-source desktop app to stop retyping the same terminal commands: save them with a name and working directory, run with one click, ask for values like a commit message, schedule them. Linux/Windows/macOS, MIT. https://github.com/somore100/Comand-launcher

## After each post

- Reply to every comment and issue within a day or two.
- Note which requests repeat, and put them in `ROADMAP.md`.
- Do not argue with criticism. Fix it or say honestly that it isn't planned.
