# Discoverability plan

How people can find Command Vault, in order of impact for the effort. Items marked **[you]** need your accounts or decisions; I can't do those from the code.

## Immediate (an hour or two, highest impact)

1. **[you] Set the repository description, website and topics** from `docs/GITHUB_METADATA.md`. GitHub search and topic pages use these.
2. **[you] Upload the social preview image** (`docs/social-preview.svg`, export to PNG). It's what shows when the link is shared.
3. **Put a real screenshot or a short GIF at the top of the README.** Screenshots already there; a 30 to 60 second GIF would be better (`docs/DEMO_STORYBOARD.md`).
4. **[you] Turn on GitHub Pages** (Settings > Pages > `main` / `/docs`) so the landing page in `docs/index.html` is live.
5. Make sure the latest release has all files, `SHA256SUMS` and readable release notes.
6. **[you] Fill in the license holder name.** `LICENSE` currently says "Copyright (c) 2026" with no name; add yours.

## Short term (the next few weeks)

1. **[you] Post the launch drafts** in `MARKETING.md`, one community per day, and answer comments.
2. **Directories:** submit to AlternativeTo, and look at: Flathub (needs a Flatpak build), Homebrew cask (macOS), winget and Scoop (Windows), the AUR (Arch), awesome-lists such as awesome-tuis/awesome-productivity (read their rules first), and Softpedia/SourceForge-style mirrors only if you want them.
3. Add a short "Compare" section to the website: how this differs from shell aliases, `make`/`just`, and launchers like Albert/Ulauncher, said honestly (it's a GUI list with working directories, schedules and input boxes, not a keyboard-driven app search).
4. Keep issues responsive and label some `good first issue` / `help wanted` (also a discovery route).
5. Write one short tutorial post (dev.to, your own blog, or the GitHub Discussions page): "Stop retyping git commands" with the real screenshots.

## Long term

1. Proper packages: Flatpak/Flathub, Homebrew, winget, AUR. Package repositories are searchable and trusted.
2. Code-sign the Windows exe and notarize the macOS build, so first-run warnings stop scaring people off.
3. A video walkthrough on YouTube.
4. A small docs site (the landing page grows into it) with pages for each use case.
5. Translations of the README and UI if people ask.

## Recommended GitHub topics

`command-launcher command-manager command-runner terminal shell script-manager developer-tools productivity desktop-app automation python tkinter cron scheduler linux windows macos mcp-server`

## Search keywords to use naturally in docs

"command launcher", "command manager", "script manager", "save terminal commands", "run commands with one click", "desktop app for shell commands", "organize scripts", "schedule commands", "cron GUI", "MCP server for running commands". Use them where they're true; don't stuff them.

## Priority table

| Item | Impact | Effort |
|---|---|---|
| Topics + description + social image | High | Very low |
| Demo GIF in README | High | Low |
| GitHub Pages landing page | Medium | Very low (already written) |
| Launch posts (Reddit, Show HN) | High, but one-off | Low to medium |
| AlternativeTo, AUR | Medium | Low |
| Flathub, winget, Homebrew | Medium, lasting | Medium to high |
| Code signing / notarization | Medium (trust) | High and costs money |
| Docs site and tutorials | Medium, builds over time | Medium |

## Promotion rules of thumb

- Be honest about what's tested and what isn't. It builds trust and cuts bad first impressions.
- Fewer, well-timed posts beat many. Don't cross-post identical text.
- Follow each community's self-promotion rules. Don't use sock puppets, bought stars or fake reviews.
- Turn feedback into issues and roadmap items, and say so publicly.

## Website and SEO

- Page title and description are already set in `docs/index.html` (keywords appear in the text naturally).
- After Pages is on, add the site URL to the repository "Website" field and to the README so search engines see links in both directions.
- Add a `sitemap.xml` and register with Google Search Console only if you start adding more pages.
- Keep the page fast: no frameworks, images lazy-loaded, no trackers (nothing here uses analytics).
