# Demo recording storyboard (30 to 60 seconds)

No demo video or GIF exists yet: the app can't be captured from the environment this file was written in. This is the script to record one yourself.

## Setup before recording

- Use a fresh, empty data folder so no personal entries show (Settings > Data Storage, or set `HOME` to a temporary folder: `HOME=$(mktemp -d) python3 main.py`).
- Make a throw-away project: `mkdir ~/demo-project && cd ~/demo-project && git init && echo hello > notes.txt`.
- Window about 1100 x 700, dark theme (the default), font size readable at 1080p.
- Record at 1920x1080, 30 fps. Linux: GNOME's built-in recorder (Ctrl+Shift+Alt+R) or OBS. Convert to GIF with `ffmpeg -i demo.mp4 -vf "fps=12,scale=900:-1" demo.gif` (keep it under about 8 MB so the README loads quickly).
- Never record real tokens, usernames in paths, or private repos. Use only the harmless commands below.

## Shots

| Time | What happens | On-screen text (optional caption) |
|---|---|---|
| 0:00 | Empty Command Vault window | "Your commands, organized" |
| 0:03 | Click **+ Add**. Name: `Project status` | |
| 0:08 | Command: `git status`. Working Directory: `~/demo-project` (use Browse) | "Pick the folder once" |
| 0:16 | Save. The entry appears in the list | |
| 0:19 | Select it, click **Run**. A terminal opens and shows `git status` output | "One click" |
| 0:26 | Back in the app: **+ Add**, name `Commit`, command `git add -A && git commit -m "{{message:update\|Commit message}}"`, same working directory | "Ask for a value each time" |
| 0:38 | Run it. The box asks "Commit message" with a live preview of the command. Type `add notes`, confirm | |
| 0:46 | The terminal shows the commit | |
| 0:50 | Add a third entry `Dev server` with `python3 -m http.server 8000`, mode **Run Silently**. Run it: the console panel prints the server log and the list shows `● running` | "Background mode" |
| 0:57 | Click **Stop**; the marker disappears | "Stop it from the app" |
| 1:00 | End card: logo, "Command Vault, free and open source", the repository URL | |

## Rules for the demo

- No destructive commands (`rm`, `git clean`, `git reset --hard`, `sudo`).
- Don't push to a real remote on camera; if you want to show a push, use a local bare repository (`git init --bare ~/demo-remote.git`, then `git remote add origin ~/demo-remote.git`).
- Don't claim anything the app doesn't do. If a step fails on camera, fix the cause and re-record.

## After recording

1. Put the file in `docs/demo.gif` (or upload the video to the release page).
2. Replace or add it under the screenshots at the top of `README.md` and in `docs/index.html`.
3. Use a still frame as the repository social preview image (see `docs/GITHUB_METADATA.md`).
