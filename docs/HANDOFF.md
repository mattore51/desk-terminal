# Handoff

Last updated: 2026-12-28, by ChatGPT.

## Repository layout (no version change)

Start at the [project README](../README.md) for installation and the [user guide](README.md) for page codes. The [file map](ARCHITECTURE.md#files) covers the new layout. When bringing in open branches, apply edits to the files under `docs/`, `desk/` and `windows/` instead of restoring old paths. Preserve the paths required by older updaters and the three top-level launchers. The dependencies, `VERSION` and updater are unchanged.

Linux checks covered Python and JavaScript syntax, 59 unit tests, all 28 pages at desktop and phone widths, and streaming quotes. SEC pages stopped at the contact prompt. Local ZIP simulations from v2.5.0 and the previous 2.17.0 layout preserved positions, preferences and watchlists. Syntax errors were rejected and failed starts rolled back. A simulated Tailscale CLI produced the setup QR code. The Windows desktop window, shortcuts and a real Tailscale connection still need hands-on testing.

## Android layout reconciliation (2026-12-28)

This draft starts from main `c015e01`, the repository layout after #24, and retains the native app and news widget from #14 plus the complete transaction safeguards from #22. The independent Home and navigation proposal #25 is not included. VERSION and versionCode remain 2.17.0 and 8. The desktop launcher and updater paths are unchanged.

The Android archive now contains the complete shared `desk/` package and its sector data. The Java bridge calls `desk_android`, avoiding a Python name collision with the relocated shared package. The package check in the draft workflow verifies the archive contents before preserving its debug APK.

Linux: all 66 tests passed with desktop DuckDB and all 66 with the Android SQLite adapter. Actual boot from a temporary archive, local HTTP access control, invalid import rejection, complete import and undo/redo passed. Chromium import and restore passed at 1280 and 390 pixels with the actual packaged server and a simulated native bridge, with no page script errors. The mobile restore control is inside Start from zero. A physical phone, native picker, signed update and Windows GUI have not been tested.

## Draft follow-up: Android 2.17.0 transactional export restore (2026-12-27)

This proposal starts from Claude's Android #14 at `c6ed6dd` (main `d2a04dd`) and ports the targeted import/restore safeguards from the older integration #18. The 2.17.0 ticker colours, 2.16.0 dividend/import guide, Android widget and existing Android version code 8 are preserved. No new VERSION, production signing, release or merge is proposed. Social Radar is a separate proposal.

- A complete v1 export must contain all seven tables; invalid data is refused before writing. No missing table silently becomes empty. The user's current data must itself be readable before replacing it.
- A single database transaction covers each complete import and complete-snapshot undo/redo, including backup rotation, the seven tables and database preferences. A late write failure rolls back the transaction. Existing portfolio-only backups still follow the earlier compatible restore path. IDs are regenerated as before; visit snapshots remain excluded by the export format.
- Alert notifications are rebuilt from committed rows, and the watch loop rechecks that a waiting alert still exists before firing it. The import and restore controls explain the data being replaced; a successful restore reloads the interface to read the restored preferences.
- Linux: 66 unit tests per engine (native DuckDB 2.0.1 and Android SQLite stand-in with pandas 2.1.4/FastAPI 0.115.14); Python and JavaScript syntax checked. Actual local HTTP smoke on both engines served the static app, refused unauthorized and incomplete requests, imported an invented portfolio, and swapped it back and forward with alerts, matches and preferences intact. Chromium at 1280px desktop and 390px simulated Android bridge (actual local server and static app; only unrelated market reads stubbed): clicked Portfolio and import file input, declined once, rejected the incomplete file, imported, then used the on-screen restore control twice; both flows ended without page script errors. Native Android file chooser and physical rendering remain untested. The branch-only debug workflow builds a temporary ARM64 APK; it uses no release key. A successful APK build is not a physical Android test.
- Before integration: compare against the then-current head of #14 and main, test the native file chooser/undo, background/foreground transitions, widget resize and real Windows update/rollback using disposable synthetic records. Do not uninstall any existing data-bearing app to install a debug APK.

## Status
`main` holds 2.17.0 (tickers stand out, pull request 20) on top of 2.16.0 (grouped dividend notes and Import help, pull request 19) on top of 2.15.1 (new icon) on top of 2.15.0 (pull request 15), approved by the owner on 2026-12-26. 2.5.0 was approved by the owner on 2026-12-24: the import fix (2.4.1, pull request 2) and Since last visit, `SINC` (pull request 1). Installed copies update to it at their next start.
Tested on Linux: unit tests, desktop and phone width, update from 2.4.1 with positions and preferences kept, rollback. Not tested: Windows, the phone through Tailscale, real overlapping broker exports, a real overnight gap between two visits.

The latest GitHub Release is `v2.5.0`, published on 2026-12-24. A copy installed from it should update itself to `main`. Claude sessions get error 403 on releases, so the owner (or ChatGPT) publishes them.

## Open pull requests (2026-12-28)
- 14: Android app. Never run on a real phone or emulator. 22 (draft) builds on it and makes the import of an export file safer.
- 21 (draft): Social Radar on 2.17.0. Needs five market sessions of data checks before a release.
- 17 and 18 (drafts): earlier work, in conflict with `main`. 21 continues 17. 22 carries over only the import safety of 18, so check the rest of 18 before closing it.

## Automatic tests (no version change)
`.github/workflows/tests.yml` runs the syntax checks and the unit tests on Windows, with the locked libraries, on each pull request and on `main`. It does not open the app window, the pages or the updater.

To run the tests on Linux, use Python 3.12 and leave out `pywin32`, which exists only for Windows. Keep the environment outside the repository:

```bash
T=$(mktemp -d)
grep -vE '^ *(#|--hash)|^pywin32==' requirements.txt | sed 's/ *\\$//' > "$T/req.txt"
uv venv --python 3.12 "$T/env"
uv pip install --python "$T/env/bin/python" --no-deps -r "$T/req.txt"
DESK_DATA="$T" "$T/env/bin/python" -m unittest discover tests
```

## 2.17.0 (tickers stand out, asked by the owner on 2026-12-27; approved by the owner on 2026-12-27)
Ticker symbols are underlined and coloured against the theme (`--tk`), news sources and headings got their own colours (`--src`, `--title`). Pull request 20, merged after 2.16.0. The Android build should take these static files.
Tested on Linux: unit tests, both themes at desktop and phone width, update from 2.16.0. Not tested: Windows, the phone through Tailscale.

## 2.16.0 (pull request 19, approved by the owner on 2026-12-27)
Grouped dividend notes (`dividendNotes` in `static/app.js`; `failed`, `unlisted` and `undated` in `/api/dividends`) and the Import help page `IMPH` with its AI prompt (`tests/test_guide.py` keeps the prompt and `importer.py` together).
Tested on Linux with live data, desktop and phone width, and an update from 2.15.1. Not tested: Windows (including the copy button in its window), the phone through Tailscale, the prompt with a real AI assistant and real statements.

## 2.15.1 (new icon, asked by the owner on 2026-12-26)
`desk-blue.ico` (same picture as the Android app in pull request 14). `app.py` repoints existing shortcuts once, through `make_shortcut.refresh_icon`; `desk.ico` holds the same picture as a fallback.
Tested on Linux: unit tests, update from 2.15.0. Not tested: Windows, so neither the shortcut change nor the icon cache.

## 2.15.0 (pull request 15, approved by the owner on 2026-12-26)
Implied volatility: `VOL`, `IV` and a block on `DES` (`volatility.py`, `/api/volatility`, table `iv_history`, `prefs.volOff`, `prefs.keepVol`). See `ARCHITECTURE.md`.
Tested on Linux with live data while New York was closed, desktop and phone width, and an update from 2.14.0. Not tested: Windows, the phone through Tailscale, quotes while the market is open, the daily saving over several days.
Not available for free: options of European listings, a volatility index of the FTSE MIB, the past implied volatility of single shares.

## 2.14.0 (pull request 4, approved by the owner on 2026-12-26)
Optional marks on `GP` for trades, earnings, SEC filings and news (`marks.py`, `/api/events`, `prefs.marks`). Built as 2.6.0, merged after 2.13.0. Trade amounts in the panel follow Hide my amounts.
Tested on Linux with live data, desktop and phone width, and an update from 2.13.0. Not tested: Windows, the phone through Tailscale, SEC filing marks against the live SEC (only a stand-in).

## Android app and import of the export file (pull request 14, not merged)
The whole terminal runs inside `android/` (see `android/README.md`). `server.py` has `POST /api/export/restore` and `PORT` has **Import export file**; both reach Windows only after a merge with a higher `VERSION`. The safety copy made before an import does not cover `alerts` and `isins`.
2.15.0 to 2.17.0 are merged into this branch. In the app the copy button of Import help goes through `DeskAndroid.copy`. The app has its own layout (`static/phone.js`, `static/phone.css`) and a News widget for the Home screen (`versionCode 8`, new launcher icon); neither has run on an Android device yet, and the widget can only be tried on a real phone.
Tested on Linux: unit tests with the desktop libraries and with the phone's library versions plus the Android stand-ins, the pages at phone width against the server as the app starts it, import and export with invented data, data kept after a restart and a changed package. The package is built and signed; its native libraries resolve.
Not tested: any Android device or emulator, Windows, the SEC document search, an update from 2.13.0 to the next desktop version (needed before merging).
Next: price alerts while the app is closed (`ROADMAP.md`).

## 2.13.0 (pull request 13, approved by the owner on 2026-12-26)
**Export portfolio** on `PORT` (`/api/export`, format in `EXPORT.md`). `app.py` now allows downloads in the window, which pywebview blocks by default. The Android app is meant to restore this file.
Tested on Linux, desktop and phone width, and an update from 2.12.0. Not tested: Windows (including the save dialog of the window), a real phone.

## 2.12.0 (branch claude/project-thread-xtfzqo, approved by the owner on 2026-12-25)
Blue theme (`prefs.colours`), line under each symbol (`prefs.qsub`), own names (`prefs.names`, Customize > Names) and ISIN stand-ins (`xray.stand_in`, `codes` in `/api/board`). Use `code()` and `nameOf()` in `static/app.js` wherever a symbol or a position name is shown. Merged after 2.11.0 and tested with it.
Tested on Linux with live data, desktop and phone width, and an update from the previous version that kept positions and preferences. Not tested: Windows, the phone through Tailscale.

## 2.11.0 (branch claude/project-thread-wsiehj)
Negative "Other" holdings and closed gains or losses (pull request 11), approved by the owner on 2026-12-25. Tested on Linux, and as an update from 2.10.0. Not tested: Windows, the phone through Tailscale.

## 2.10.0 (branch claude/project-thread-wsiehj)
Cash and other holdings (`holdings` table, `/api/holding`). Not found on Yahoo and to be typed by hand: Italian government bonds (BOT, BTP) by ISIN, several bank money market funds. Pull request 4 must keep 2.10.0 or higher in `VERSION` if merged later.
Tested on Linux with live data and an update from 2.9.0. Not tested: Windows, the phone through Tailscale.

## 2.9.0 (branch claude/project-thread-wjvypr)
The example portfolios can be seen as invested 1, 5 or 10 years ago, each with EUR 10,000 (`examples.py`; `OLDER` holds the stand-in funds). Pull request 4 must keep 2.9.0 or higher in `VERSION` if merged later.
Tested on Linux with live data, all five examples at all three periods, desktop and phone width, and an update from 2.8.0 that kept the positions. Not tested: Windows, the phone through Tailscale.

## 2.8.0 (pull request 8, approved by the owner on 2026-12-25)
Eye button next to Customize and a tick in Customize > General (`prefs.hideAmounts`). `eur`, `eurS`, `qty` and `own` in `static/app.js` print `*****`; use them for any new figure that belongs to the user. Tested on Linux at desktop and phone width and as an update from 2.7.0. Not tested: Windows, the phone through Tailscale.

## 2.7.0 (pull request 6, approved by the owner on 2026-12-25)
Dividends on `PORT`, `DIV`, `DES`, `GP` and `SINC` (see `CHANGELOG.md` and `ARCHITECTURE.md`). Merged after 2.5.2 and tested with it. Pull request 4 must keep 2.7.0 or higher in `VERSION` if merged later.
Tested on Linux with live data and an update from 2.5.2. Not tested: Windows, the phone through Tailscale.
Next: read the dividend rows of broker files, which would give the net amounts really paid.

## 2.5.2 (pull request 7, approved by the owner on 2026-12-25)
Details panel next to the company name (`/api/peek`, `peekBody` in `static/app.js`). Tested on Linux at desktop and phone width and as an update from 2.5.1. Not tested: Windows. Pull request 4 and the dividends work (2.7.0) touch nearby code: whoever merges later merges `main` first and keeps the higher `VERSION`.

## 2.5.1
The change on the chart follows the picked period (pull request 5), approved by the owner on 2026-12-24. Pull request 4 (2.6.0) has `main` merged into it.

## Done in this session
- File import, example portfolios and candle size. See `CHANGELOG.md` and the import section of `ARCHITECTURE.md`.

## Tested on Linux, with Python 3.12 and live data
- `python -m unittest discover tests`.
- Invented files in the layouts of Scalable Capital, Trade Republic, Revolut and a US broker, a German list of positions, and two real exports of an Italian broker (not in the repository). Each was also read twice without duplicates.
- The five examples open and close without changing the user's positions.
- Candle sizes on a US share, a European fund and a cryptocurrency.
- All pages at desktop and phone width without script errors.
- A 2.3.0 installation updates to 2.4.0 and keeps `seed.json` and positions. Broken builds are refused or rolled back.

## Not tested
- The Windows window, installer, and choosing or dropping a file inside that window.
- The phone through Tailscale. Only the phone layout was checked.
- Real exports of other brokers.
- SEC pages, which need a contact email.

## Known issues
- Yahoo sometimes throttles the market map and the screener (error 502 with a message).
- Yahoo finds some funds by ISIN only on one exchange, such as Stuttgart. The symbol can be changed in the preview.
- Imports leave out dividend rows (dividends are calculated from Yahoo), futures and old binary `.xls` files. A split is not applied to past operations.
- There is no license.

## Next steps
1. The owner opens the app on Windows and checks that it says 2.17.0, that positions and preferences are still there, and that the icon, `PORT` and `VOL` work. Then the same from the phone.
2. The owner tries the Android app (pull request 14, then 22) on a real phone.
3. Then, one at a time: Windows update and rollback checks, sector radar, screener changes, portfolio history.
