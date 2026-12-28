# Handoff

Last updated: 2026-12-28, by ChatGPT.

## Home review

Branch `chatgpt/home-and-stock-navigation` starts at `c015e01` on `main`. **Draft for owner review. Keep VERSION at 2.17.0. No merge or release until the owner approves.**

| Task | Implemented here | Review still needed |
| --- | --- | --- |
| Startup | New profiles start on HOME. Existing first pages, tabs, hidden entries and menu order survive. | On an upgraded profile, select Home explicitly under Customize → Home. Confirm both launch choices on Windows and phone. |
| Layout | Desktop keeps side columns. Phone uses one scrolling view with a short portfolio strip, session clock, three US movers, index ETFs and news. Each layout has its own ordering and visibility. | Check portrait and landscape on a real phone. Move ETFs above movers, reload and verify that desktop stays unchanged. Test the eye. |
| Stock | Press the symbol for a two-column directory. Use Find or the three dots beside a mover for temporary browsing. Tapping the row selects it. | Try NVDA → MSFT → company news → Back to NVDA. Decide whether to retain the list or prototype a radial menu. |
| Sessions | HOME and HOUR share the scheduled 23/5 timeline. Symbols keep their own last trade age. | Check a real overnight transition and venue-specific holiday exceptions. The app has no broker or halt status feed. |

**For the next contributor.** Read [Home and navigation](ARCHITECTURE.md#home-and-navigation) before editing `static/app.js`. This branch changes the shared web interface. Android PRs 14 and 22 remain separate. Check their UI settings merge, restore allowlist and support for the calendar, quotes, portfolio, movers and news before integrating. Preserve the new preference keys and the old phone migration. Social Radar PR 21 should register any new pages in the appropriate group and keep its existing opt-in behavior. Do not copy an older full UI file over this branch.

Linux verification used disposable data, 63 unit tests, Python and JavaScript syntax checks, a live service, all 29 pages at desktop and phone widths, and narrow layouts down to 320 px. SEC pages stopped at the contact prompt. One New York Times feed failed through the proxy while other news loaded. Tested live symbol lookup and return, streaming, separate layouts and privacy. At 375 × 667, three movers fit above the bottom bar. At 844 × 390 with touch emulation, the session clock and movers sit side by side. Both phone section orders survived reloads. A 2.17.0 database with a sample position, watchlist and preferences survived reopening. Local ZIP simulations covered a successful update, syntax rejection and failed-start rollback with a test-only version. No Windows GUI, physical phone, Tailscale or standalone Android test.

Run `python tests/home_browser.py` with Python Playwright and Chromium for the optional offline browser checks. All requests are intercepted. The regular unit suite covers New York calendar boundaries. Neither test requires a personal account.

## Repository layout (no version change)

Start at the [project README](../README.md) for installation and the [user guide](README.md) for page codes. The [file map](ARCHITECTURE.md#files) covers the new layout. When bringing in open branches, apply edits to the files under `docs/`, `desk/` and `windows/` instead of restoring old paths. Preserve the paths required by older updaters and the three top-level launchers. The dependencies, `VERSION` and updater are unchanged.

Linux checks covered Python and JavaScript syntax, 59 unit tests, all 28 pages at desktop and phone widths, and streaming quotes. SEC pages stopped at the contact prompt. Local ZIP simulations from v2.5.0 and the previous 2.17.0 layout preserved positions, preferences and watchlists. Syntax errors were rejected and failed starts rolled back. A simulated Tailscale CLI produced the setup QR code. The Windows desktop window, shortcuts and a real Tailscale connection still need hands-on testing.

## Status
`main` holds 2.17.0 (tickers stand out, pull request 20) on top of 2.16.0 (grouped dividend notes and Import help, pull request 19) on top of 2.15.1 (new icon) on top of 2.15.0 (pull request 15), approved by the owner on 2026-12-26. 2.5.0 was approved by the owner on 2026-12-24: the import fix (2.4.1, pull request 2) and Since last visit, `SINC` (pull request 1). Installed copies update to it at their next start.
Tested on Linux: unit tests, desktop and phone width, update from 2.4.1 with positions and preferences kept, rollback. Not tested: Windows, the phone through Tailscale, real overlapping broker exports, a real overnight gap between two visits.

The latest GitHub Release is `v2.5.0`, published on 2026-12-24. A copy installed from it should update itself to `main`. Claude sessions get error 403 on releases, so the owner (or ChatGPT) publishes them.

## Open pull requests (2026-12-28)
- [25](https://github.com/mattore51/desk-terminal/pull/25) (draft): Home and stock navigation. See [Home review](#home-review).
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
