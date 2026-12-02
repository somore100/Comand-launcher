# GitHub repository metadata (to set by hand)

These live in the repository settings on github.com, so they can't be changed from the code. Paste them in under **Settings > General** (description, website, social preview) and the gear icon next to **About** on the repository home page (description, website, topics).

## Description (one line, 350 characters max)

```
Desktop app to save, organize and run your frequently used terminal commands, scripts and programs, with input boxes, schedules and one-click launching. Python/Tkinter, for Linux, Windows and macOS.
```

Short alternative: `Your frequently used terminal commands, finally organized in one desktop app.`

## Website

The landing page in `docs/index.html` once GitHub Pages is on (see below): `https://somore100.github.io/Comand-launcher/`. Until then, leave it empty.

## Topics

All of these describe things the project actually does. Each topic is a single word (lowercase letters, numbers and hyphens, no spaces). In the About dialog, type one topic, press Enter, then the next; pasting the whole list at once joins them into one invalid tag.

- command-launcher
- command-manager
- command-runner
- terminal
- shell
- script-manager
- developer-tools
- productivity
- desktop-app
- automation
- python
- tkinter
- cron
- scheduler
- linux
- windows
- macos
- mcp-server

(GitHub allows up to 20 topics.) Leave out anything not true, such as `docker`, `electron` or `gui-framework`.

## Longer About text (for the README top, release pages and directories)

> Command Vault is a free, open-source desktop app for people who keep retyping the same commands. Save a command, script or program once, give it a name and a working directory, and run it with one click in a terminal window or silently in the background. It can ask you for values before each run (for example a commit message), run entries on a schedule or at login, and, if you choose, let an AI assistant run the entries you allow. Written in Python with Tkinter; your data is one JSON file on your own disk.

## Social preview image

- Size 1280 x 640 px (minimum 640 x 320), PNG or JPG, under 1 MB. Set it in **Settings > General > Social preview**.
- `docs/social-preview.svg` is a ready design. Export it to PNG, for example: `inkscape docs/social-preview.svg -o social-preview.png -w 1280`, or open the SVG in a browser and take a screenshot at 1280 x 640.
- Better: replace the right half with a real screenshot of the app once you have a good one.

## Turning on the website (GitHub Pages)

1. Settings > Pages.
2. Source: **Deploy from a branch**, branch `main`, folder `/docs`.
3. Wait a minute, then open `https://somore100.github.io/Comand-launcher/`.

Nothing is published until you do this.

## Release page checklist

- Title: the version, e.g. `v1.8.2`. The body is filled in from `CHANGELOG.md` by the release workflow.
- Mark the newest as **Latest**. Don't mark pre-releases as latest.
