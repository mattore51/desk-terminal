# Handoff

Last updated: 2026-12-27, by ChatGPT (isolated Android integration candidate).

## Android integration on 2.15.1 (draft only)
- Main baseline `da32fb0` retains event-chart features, implied volatility, new desktop icon and shortcuts. The Android code from draft #14 (`d180d8d`) applies without source conflicts; the only overlapping textual conflict was CHANGELOG. Neither main nor #14 has been changed. VERSION remains 2.15.1.
- The standalone Android layout, local guarded server, import/export and news widget remain. The native WebView only permits its assigned localhost HTTP port; the widget does not rely on Android 26-only file APIs on API 24; standalone startup now includes the daily volatility thread.
- Export replacement is validated and transactional on both databases; the last safety copy also restores alerts, matches and UI preferences. Older portfolio-only backups remain readable.
- Verified on isolated Linux data: 62 unit tests on DuckDB, 62 on the Android SQLite stand-in with FastAPI 0.115.14/pydantic 1/pandas 2.1; JS parse checks; Android SDK35 AAPT2 resource compilation/linking; actual Android Python startup in Linux, local guard and authenticated API, basic Chromium layout on 390px (native bridge simulated and ordinary browser) and 1280px, route availability for charts/volatility. Live market data and exhaustive pages were not verified; external feed errors and shutdown-time worker errors appeared during the limited browser test.
- Not verified: Gradle APK build (AGP 8.10.1 plugin unavailable in the configured repositories in this environment), Chaquopy's packaged Python 3.13/ARM runtime, native Java execution/WebView and widget, signing/update on a device, live quote streaming, Windows or Tailscale. No APK or release produced.
- Next: build with JDK/Gradle and Google Maven access, run an ARM64 Android installation and same-key upgrade in an isolated test profile, verify import/picker, widget, volatility, chart options, and desktop/Tailscale regression. Social Radar draft #17 stays independent during its monitoring pilot; integrate only after validation on both candidates, retaining all newer features.


## Status
`main` holds 2.15.1 (new icon) on top of 2.15.0 (pull request 15), approved by the owner on 2026-12-26. 2.5.0 was approved by the owner on 2026-12-24: the import fix (2.4.1, pull request 2) and Since last visit, `SINC` (pull request 1). Installed copies update to it at their next start.
Tested on Linux: unit tests, desktop and phone width, update from 2.4.1 with positions and preferences kept, rollback. Not tested: Windows, the phone through Tailscale, real overlapping broker exports, a real overnight gap between two visits.

The latest GitHub Release is still not `v2.5.0`: Claude sessions get error 403 on releases, so the owner (or ChatGPT) publishes it on the merge commit `4d28b9b` with `DeskTerminal-2.5.0-Windows.zip`.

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
1. The owner publishes the release `v2.5.0`.
2. The owner reopens the app on Windows and checks the version, the import, `SINC` and the phone.
3. Then, one at a time: Windows update and rollback checks, event chart (2.6), sector radar (2.7), screener changes (2.8), portfolio history (2.9).
