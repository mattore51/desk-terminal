# Handoff

Last updated by mattore51 on 2026-12-31.

## Private portfolio sync, Android build 17, unreleased

Based on main at bfa0b9b. Build 16 is the published stable predecessor. Windows stays at 2.30.0. See [setup and CSV format](../android/README.md#private-portfolio-sync-on-android). The native connection reads a private main branch in the foreground. It keeps an encrypted connection outside the portfolio and applies a validated, broker-scoped transaction with a complete safety copy. A changed local baseline blocks automatic replacement. Never add a real repository name, holdings, credentials or fixtures derived from personal data.

Windows and Android adapters each passed 138 offline tests with synthetic data. Checked 28 desktop and 30 Android routes at 390 and 1366 pixels with offline responses, with 19 unavailable screens per run and no uncaught script errors. Eight Robolectric checks passed and the Windows-incompatible provider check was skipped. The ARM64 APK and instrumentation tests compiled. The stable signing certificate matched build 16. No release was published for build 17.

No emulator or physical device was available. On a disposable test profile and synthetic private repository, run PortfolioAccessTest and isolation instrumentation, exercise the native dialog and Android Keystore, update over build 16, check live GitHub and Yahoo access, revoke the token and confirm watchlist, notification and widget behavior. Verify conflict review after local edits and an interrupted connection. Leave existing installations and real portfolios untouched.

## Stable Android updates, build 16, unreleased

This builds on PR #50 at `972f5301e3904b59d4f90b95c18e0d2d8e3a38be`. The Windows version remains 2.30.0. The stable identity is `io.github.mattore51.deskterminal.stable`. Its certificate fingerprint is in `android/stable.sha256`. The signing key is private and separate from CI. Never replace the key, change the stable ID or reuse a published code. See [the stable build guide](../android/README.md#stable-android-updates).

Updates check public GitHub releases while the app is in use. The installer opens only after native confirmation, package and certificate checks and a validated local export. Preview and Test 15 users must export and import once. Leave the source app intact. No public release was created.

On Windows, all 130 Python and browser tests passed with both the Windows libraries and Android adapters. Synthetic update tests covered preservation across program replacement, restore, invalid data and storage failure. Robolectric passed eight tests locally. The AndroidX provider test requires slash paths and runs in the Ubuntu Android workflow. The signed APK and instrumentation APK compiled. ADB found no phone and this host has no hardware virtualization. No device installation, real installer permission flow or public stable download was tested. Before distribution, use two successive signed builds on a disposable phone, check upgrade and cancellation with synthetic data, verify widget and notification state and recover an export. No changes were made to the earlier draft branches.

## Private Android test 15, unreleased

Base `bcd9ceedf9037d06e63a9846cbfcc3ae4260ad7d` includes the Android work from #14. This branch integrates #48 at `b898e603730cc35c7fe5ef515072734dc2dd353b` and #49 at `e050444ff894ba75137dd29349eb02af0830b67c`. Both changelog entries survive the conflict. Windows stays at 2.30.0 and keeps embedded TradingView. Android uses versionCode 15.

Android Preview 2.30.0 still has the shared WebView issue from #45. This build installs separately and cannot patch that installation. Until a signed update is available, avoid TradingView in the old preview. No preview key was available. The private build uses `io.github.mattore51.deskterminal.test15` and a dedicated test key. Keep the APK and signing material out of Git. See [build instructions](../android/README.md#private-test-build).

The terminal WebView alone registers DeskAndroid. It uses its own loopback origin and blocks frames. ChartActivity has no native interface and limits network requests to the chart provider over HTTPS. The server checks the launch cookie, host, origin and browser request context. An imported TradingView setting survives, while the Android Chart page keeps the Desk chart. Long ticker lists wrap on News. The welcome screen and widget cache use streams compatible with Android 7.

### Evidence on Windows with synthetic data

Python 3.12 with locked Windows dependencies passed 127 tests. The same 127 passed with the Android SQLite, OpenBB and Edgar adapters. Each run included seven Chrome tests. These checked News at 320, 360, 390 and 720 pixels, simulated quote updates, menus, chart selection and a new candle after opening TradingView. Widget filtering, price alerts, overlapping imports, rejected restores, backups, drawings, undo and redo passed. Python compilation and the JavaScript syntax check passed.

Disposable HTTP servers passed export, import, rejected incomplete restore, undo and redo. The Android server rejected outside origins even with a session cookie. Chrome blocked three foreign or data frames under Android policy. At 390 and 1366 pixels navigation covered 28 desktop and 30 Android routes without uncaught errors. In each mode 19 routes exercised the offline response only.

Robolectric on API 35 passed three tests for the separate chart, its Back button, bridge absence, request and input restrictions, and a synthetic widget cache. The ARM64 APK passed signature and alignment checks. Its DEX registers the interface only in MainActivity. The instrumented test APK compiled.

### Remaining device checks

No phone was connected and hardware virtualization was disabled. No emulator or physical device ran this build. Run the instrumentation suite on a disposable ARM64 profile. Check cold start, live TradingView assets, Back, News scrolling, the file picker, synthetic restore, widget placement and resize, notification permission and scheduled delivery. The host tests do not verify Android WebView execution, live providers or upgrade continuity.

## Mobile navigation and ticker performance (released in 2.30.0)
- In `static/app.js`, More and the grouped All menu share `phoneDirectory` with Help. `static/phone.js` supplies the Android icons and company picker. The desktop menu, desktop guide and the browser's ungrouped option remain available.
- `paintTape` previously treated a hidden strip as one pixel wide. A quote batch arriving while the menu was open could leave thousands of buttons for the next page to lay out. At 390 px with 12 simulated quotes, Chromium created 9,360 ticker buttons before the fix and 24 afterwards. The phone defers hidden price rows and longer-period trends. The live subscription stays in place.
- Run `python -m unittest discover tests` with Python Playwright and a Chromium executable on PATH for the optional offline checks in `tests/test_mobile.py`. Linux checks used DuckDB and the repository's OpenBB and Edgar Android adapters. Also checked navigation in Chromium against a disposable server, including live prices and returning to the same scroll position. SEC pages requested their contact setup. One external news source failed at the proxy.
- No changes to saved preferences, server APIs, VERSION or Android versionCode. The Android package needs a rebuild with the updated static files. No device, signed APK, Windows or upgrade test yet.

## 2.30.0 (TradingView chart as an alternative on GP; asked by the owner on 2026-12-30; approved by the owner on 2026-12-30)
`desk/tradingview.py` (which widget symbol stands for ours: only markets seen to work in the free widget), `/api/tradingview/{symbol}`, `frame-src https://s.tradingview.com` in the CSP, `prefs.chartSource` (`desk` by default), `showTradingView` in `static/app.js`. The Android build needs the new module, the server and static changes, and the one line added to `MainActivity.java`.

## 2.29.0 (Gold and black default theme, background brightness; asked by the owner on 2026-12-29)
`static/gold-wide.webp` and `gold-tall.webp` (rendered once from Gradient Studio: Ribbon, Thread), the last block of `static/style.css`, `paintColours` in `static/app.js`. `prefs.colours` defaults to `gold`; `prefs.goldPlan` marks that the one-time move from `blue` was done; `prefs.bgLight` is the brightness. The Android news widget still has only its blue and amber looks. The Android build needs the static files.

## 2.28.2 (drawings restored by Import export file; waits for approval)
`read_drawings` and `replace_export` in `server.py`. The Android build needs the server change.
Tested on Linux: unit tests, export and restore over HTTP, update from 2.28.1. Not tested: Windows, a phone, the button in a browser.

## 2.28.1 (pinned taskbar icon; asked by the owner on 2026-12-29; approved by the owner on 2026-12-29)
`windows/taskbar.py` (ctypes) gives the process, its window and its shortcuts the identity `DeskTerminal.App`. `app.py` calls it; `make_shortcut.refresh` visits old shortcuts once. A pin of the bare Python icon made earlier has to be removed by hand.

## 2.28.0 (grouped menu, Back button, tucked bars; asked by the owner on 2026-12-29; approved by the owner on 2026-12-29)
`paintMenu`/`paintNav` and `go`/`popstate` in `static/app.js`, `index.html`, the last block of `style.css`. New `prefs.groupMenu` (on) and `prefs.tucked` (off). No server change. Groups live in `GROUPS`. The stock preview and symbol lookup of pull request 25 are not included. The Android app keeps its own header, back button and More page: there `paintNav`, `paintTuck` and the history entries do nothing.

## 2.27.0 (ruler and drawings, asked by the owner on 2026-12-29; approved by the owner on 2026-12-29)
`static/draw.js` (new: ruler, lines, boxes, smooth wheel), `/api/drawings/{symbol}` in `server.py` (one `settings` row for each symbol, apart from `ui` and its size limit; also in the export as `drawings`). `clearChart` and `dropChart` call `stopDrawing`. Built on top of 2.26.0. The Android build needs the new static file and the server routes.
Tested on Linux with live data at desktop and phone width (touch emulated). Not tested: Windows, a real phone, the phone through Tailscale.
Next: more drawing tools if wanted.

## 2.26.0 (break-even line and larger chart, asked by the owner on 2026-12-29; approved by the owner on 2026-12-29)
`/api/breakeven` in `server.py`; in `static/app.js` `breakevenLine`, `tradeMarks`, `clearChart` (the chart object is now kept between renders of `GP`: anything added to it must be removed there) and `prefs.myPosition`, `chartSize`, `chartNews`. The Android build needs the server route and the static files.
Still open: the owner asked to improve the "day by day" calculation of the charts; which figure looks wrong is being asked.

## 2.25.0 (pull request 37, tickers on the news; approved by the owner on 2026-12-29)
`desk/tickers.py` (matching), `tag`, `leaders` (table `people`, officers from Yahoo in the background) and `/api/newstags` in `server.py`; `prefs.newsTagged` and `prefs.newsWords`. Feed items carry a short `text` that `tag` reads and removes: tag before `merge_news`. The Android build needs the new module, the server and static changes, and its `headlines` and `my_news` must still go through `tag`.
Symbols that Yahoo itself attaches to its per-share news are kept, even when the headline does not name the company.
Tested on Linux with live data: unit tests, NEWS page, News column and Customize at desktop and phone width, update from 2.24.0. Not tested: Windows, the phone through Tailscale.

## 2.24.0 (chart indicators, phase 2; asked by the owner on 2026-12-29; merged by the owner on 2026-12-29)
Only `static/indicators.js` and the indicator section of `static/app.js` (and tests): no server change, no new file, saved `prefs.indicators` stay valid. The Android build needs the two static files.
An entry in `INDICATORS` now says its colours (`colors`), how each line is drawn (`lines`), `guides`, `ahead` (drawn past the last candle) and `turns` (colour follows the second array). Calculations were compared with TA-Lib on random candles (SAR differs only in its first 15 candles, where the start is a convention).
Next: phase 3, the rest of TradingView's list in groups, and drawing tools if wanted.

## 2.23.0 (chart indicators, phase 1; asked by the owner on 2026-12-28; merged by the owner on 2026-12-29)
`static/indicators.js` (formulas and limits), `indicatorLayer` in `static/app.js`, `prefs.indicators`, `/api/chart?warm=1` (earlier intraday candles; bars now carry the exchange day as a 7th field). The Android build needs the new static file and the server change.
The owner chose to write the formulas on the existing chart library. Next: Stochastic, ATR, ADX, OBV, Supertrend, Ichimoku, SAR, CCI, MFI; then the rest of TradingView's list in groups, and drawing tools if wanted.

## 2.21.0 (pull request 28, your own line below the all-time high; approved by the owner on 2026-12-29)
`prefs.ruleDrop` (string, default `'60'`), `ruleDrop()` in `static/app.js` and `rule_drop()` in `server.py`. The Android build needs both halves: the static files and the two server changes (`/api/rule` and rule alerts).
Tested on Linux: unit tests, RULE, daily chart, Customize and alerts in a browser at desktop and phone width, update from 2.17.0. Not tested: Windows, the phone through Tailscale.

## Repository layout (no version change)

Start at the [project README](../README.md) for installation and the [user guide](README.md) for page codes. The [file map](ARCHITECTURE.md#files) covers the new layout. When bringing in open branches, apply edits to the files under `docs/`, `desk/` and `windows/` instead of restoring old paths. Preserve the paths required by older updaters and the three top-level launchers. The dependencies, `VERSION` and updater are unchanged.

Linux checks covered Python and JavaScript syntax, 59 unit tests, all 28 pages at desktop and phone widths, and streaming quotes. SEC pages stopped at the contact prompt. Local ZIP simulations from v2.5.0 and the previous 2.17.0 layout preserved positions, preferences and watchlists. Syntax errors were rejected and failed starts rolled back. A simulated Tailscale CLI produced the setup QR code. The Windows desktop window, shortcuts and a real Tailscale connection still need hands-on testing.

## Android app: start screen, bottom bar and loading speed (pull request 14)

- The owner asked on 2026-12-29 to bring in the Android and Home work of pull requests 18, 22, 25 and 27: see the next section.
- Not tested on a device: the start screen from Java, the new bar, and the real speed on a phone (news timing was measured with a simulated network).

## Home and armour intro in the Android app (pull request 14, asked by the owner on 2026-12-29)
- `static/home.js` is the Home page of pull request 25, rewritten to run only inside the app (`window.DeskAndroid`), so the computer layout does not change. It uses `desk/nyse.py` for the US session hours and `server.py` keeps each movers list on its own when one fails. If pull request 25 is merged into `main` later, replace `home.js` with its Home instead of keeping both.
- Not taken from pull request 25, because the owner's bottom bar and More pages of 2026-12-28 win or because it changes the computer: the grouped menu, the stock directory with a temporary preview, the symbol button in the header and the landscape layout.
- A new installation of the app opens Home; an existing one keeps its first page.
- The startup armour (`static/armor.js`, run by `static/intro.js`) is the owner's choice of 2026-12-29: both openings, random at each start.
- Tested on Linux: unit tests with desktop and phone libraries, Home, menu, charts and pages at phone width against the server as the app starts it, update of saved data from 2.20.0, import and undo in a computer browser. Not tested: any Android device or emulator, the Java start screen, Windows, Tailscale.
- `main` 2.23.0 (chart indicators) is merged in on 2026-12-29, versionCode 12. On the phone the Indicators button has its own row under the two dropdowns. Tested on Linux: 86 unit tests with both sets of libraries, every page at 360 px against the server as the app starts it, RSI and MACD added and kept after a reload, and data saved by the 2.22.0 app kept.

## 2.22.0 (pull request 30, curtain intro; approved by the owner on 2026-12-29)
Desktop only: `app.py` loads the terminal with `?intro=1` and `static/intro.js` opens the welcome screen over it; `unveil` in `app.js` waits for it (`window.introHold`). The owner approved the desktop example, asking for a bit more blur and slightly slower. A phone version (gold armour plates) is still a video example waiting for the owner's choice: not in the code.
Tested on Linux together with 2.21.0: unit tests, every page at desktop and phone width with live data, the curtain and skipping it, updates 2.20.0 to 2.21.0 to 2.22.0 with positions, watchlist, alerts and preferences kept, a broken build and the rollback. SEC pages stopped at the contact prompt. Not tested: Windows, the phone through Tailscale.

## 2.19.0 (chart page, asked by the owner on 2026-12-28; approved by the owner on 2026-12-29)
No full blanking on button presses (`render` in `static/app.js`, class `busy`), desktop columns for the price figures, dropdowns for period and candle, larger period percentage, event buttons moved out of `GP` (still in Customize).
Tested on Linux with live data at desktop and phone width, and an update from 2.17.0. Not tested: Windows, the phone through Tailscale.

## Safer import of an export file (from ChatGPT's pull request 22, now part of pull request 14)
A complete v1 export must hold all seven tables, or nothing is written. One database transaction covers each import and its undo and redo, the safety copy is a complete export, and alert notices are rebuilt from the saved rows. Older portfolio-only copies still restore as before. The debug build workflow of that proposal is not taken.

## Status
`main` holds 2.22.0 (pull request 30) on top of 2.21.0 (pull request 28) on top of 2.20.0 and 2.19.0, described in this file, on top of 2.17.0 (tickers stand out, pull request 20) on top of 2.16.0 (grouped dividend notes and Import help, pull request 19) on top of 2.15.1 (new icon) on top of 2.15.0 (pull request 15), approved by the owner on 2026-12-26. 2.5.0 was approved by the owner on 2026-12-24: the import fix (2.4.1, pull request 2) and Since last visit, `SINC` (pull request 1). Installed copies update to it at their next start.
Tested on Linux: unit tests, desktop and phone width, update from 2.4.1 with positions and preferences kept, rollback. Not tested: Windows, the phone through Tailscale, real overlapping broker exports, a real overnight gap between two visits.

The latest GitHub Release is `v2.5.0`, published on 2026-12-24. A copy installed from it should update itself to `main`. Claude sessions get error 403 on releases, so the owner (or ChatGPT) publishes them.

## 2.20.0 (Market insight on the chart, asked and approved by the owner on 2026-12-29)
Built on top of 2.19.0 (pull request 29), merged before it. `desk/insight.py`, `/api/insight`, `insightBody` in `static/app.js`, `prefs.insight`. Free data only; a written AI summary would need a key and the owner's choice. The Android build needs both the route and the static files.
Tested on Linux with live data, desktop and phone width, and an update from 2.19.0. Not tested: Windows, the phone through Tailscale.

## Open pull requests (2026-12-28)
- 14: Android app. Never run on a real phone or emulator. The import safety of 22 (draft) and the Home of 25 are now part of it.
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
The whole terminal runs inside `android/` (see `android/README.md`). `server.py` has `POST /api/export/restore` and `PORT` has **Import export file**; both reach Windows only after a merge with a higher `VERSION`. The safety copy made before an import is a complete export.
2.15.0 to 2.17.0 are merged into this branch. In the app the copy button of Import help goes through `DeskAndroid.copy`. The app has its own layout (`static/phone.js`, `static/phone.css`) and a News widget for the Home screen (`versionCode 8`, new launcher icon); neither has run on an Android device yet, and the widget can only be tried on a real phone.
Tested on Linux: unit tests with the desktop libraries and with the phone's library versions plus the Android stand-ins, the pages at phone width against the server as the app starts it, import and export with invented data, data kept after a restart and a changed package. The package is built and signed; its native libraries resolve.
Not tested: any Android device or emulator, Windows, the SEC document search.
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

## Notifications in the Android app (pull request 14, asked by the owner on 2026-12-29)
- `desk/notify.py` (what to show, remembered in `data/notified.json`), `fire` and `/api/followed` in `server.py`, `Watch.java` and `WatchJob.java`; `prefs.newsAlerts`, `newsAlertOff`, `newsAlertSince`.
- Pull request 43 brought most of this into `main`. The branch now holds `main` 2.29.0 (versionCode 14) plus what is under Unreleased in the changelog; the news widget keeps its blue and amber looks, as the owner asked.
- With 2.29.0, tested on Linux at phone width with a stand-in for Android: gold and blue themes, brightness, drawing by touch, menus, notification choices, and saved data from the 2.26.0 app (blue moves to gold once, amber stays). Not tested on a device.
- Tested on Linux earlier: unit tests, the background check on live prices and news, the new pages at phone width with a stand-in for the Android side, the widget data, saved data from the 2.23.0 app, the computer pages. Not tested: any Android device or emulator, so no real notification, permission prompt, job or widget; Windows; Tailscale.

## Android reconciliation with mobile navigation (2026-12-30)
- Reconciled pull request 14 with main at `855fc028c64f85ae25b0350344733dad70de091f` (pull request 46). The sole merge conflict was the changelog; both sets of notes are retained. The mobile ticker, Help, landscape and deferred Prices behavior remains in the source.
- Added offline tests for widget ticker summaries and filtering. Syntax checks passed and 112 unit tests passed each with native DuckDB and the Android SQLite stand-in (OpenBB and Edgar stand-ins in both runs). Tests used synthetic data only. The optional four Chromium integration tests could not run because the installed launcher lacks its binary and the Playwright download was unavailable.
- No version or Android versionCode change, external iframe, or new service. Requires Windows CI, actual Android build and phone testing before a package is distributed. The old draft remains untouched.

## Android package 2.30.0 (2026-12-30)
- Built from main (2.30.0) plus one phone-only fix in `static/phone.css` (long ticker lists wrap). `versionCode` is 15; the next package uses 16.
- Checked on Linux at phone size with invented data: update from the 2.29.0 data (portfolio, watchlist, drawings, theme and start page kept), More menu, Help, News width, TradingView switch. Not tried on an Android device or emulator, or on Windows.
