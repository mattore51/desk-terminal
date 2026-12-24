# Handoff

Last updated: 2026-12-24, by Claude.

## Status
Version 2.3.0 is merged into `main` (pull request 1, merge commit `9bb2f97`), so installed copies update to it.
The GitHub Release `v2.3.0` is **not created yet**: GitHub refused it from Claude's session. The owner has the package `DeskTerminal-2.3.0-Windows.zip` and publishes it by hand. Until then the download link in `README.md` does not work.

## Done in this session
- Compared 2.3.0 (built with ChatGPT) with 2.2.0 in this repository. No 2.2.0 file was missing and nothing had been changed here in the meantime.
- Added 2.3.0 without functional changes, and wrote the project documents.
- Added a few private file names to `.gitignore`.

## Tested on Linux, with Python 3.12 and live data
- The server starts with an empty profile. Streaming and polling both deliver prices.
- All 23 pages open at desktop and phone width without script errors.
- A customized 2.2.0 profile keeps its position, watchlist, first page, time zone, widths, hidden rows and own ticker. Only the documented change to the price groups happens.
- The 2.2.0 updater installs 2.3.0 from the real `main` branch and keeps `seed.json`. Broken, incomplete and crashing builds are refused or rolled back.

## Not tested
- The Windows window, installer, welcome screen and taskbar alerts.
- The phone through Tailscale. Only the phone layout was checked.
- SEC pages, which need a contact email.

## Known issues
- Yahoo sometimes throttles the market map and the screener (error 502 with a message). 2.2.0 behaves the same way.
- The 2.3.0 migration switches off four price groups once, also for people who had chosen them.
- There are no automated tests and no license.

## Next steps
1. Publish the release `v2.3.0` on commit `9bb2f97` with the Windows package, then remove the note above.
2. The owner opens the app on Windows, lets it update and checks the window and the phone.
3. Add automated tests (see `ROADMAP.md`).
