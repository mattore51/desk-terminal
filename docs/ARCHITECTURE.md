# Architecture

Desk Terminal is a local web app: a FastAPI server on `127.0.0.1:8765` and a plain JavaScript page, shown in a pywebview window.
There is no build step and no cloud backend.

```
app.py (window) -> updater.py (new version?) -> server.py (API) -> static/ (page)
                                                  |- desk/live.py      price stream
                                                  |- desk/research.py  sources, screener, holders
                                                  |- desk/xray.py      fund contents
                                                  |- desk/nyse.py      exchange calendar
                                                  |- english.py        translation
                                                  `- DuckDB            local data
```

## Files

Paths below start at the repository root. The Windows launchers stay at the top level so existing instructions keep working. Installed versions validate the main branch ZIP against a fixed list in `updater.NEEDED`. Keep those paths in place, including the root Python modules, dependency files, `VERSION` and core files in `static/`. Older installations may still contain copies of moved files, so import modules through their package names.

| Directory | Contents |
| --- | --- |
| [desk/](../desk/) | Market data, research and portfolio modules |
| [docs/](./) | User guide, export format, architecture, handoff, roadmap and changelog |
| [static/](../static/) | Browser and desktop interface, fonts and icons |
| [tests/](../tests/) | Unit tests |
| [windows/](../windows/) | Windows helper scripts, shortcut icons and bundled wheels |

### Entry points and modules

| File | Role |
| --- | --- |
| `app.py` | Desktop window, welcome screen, taskbar alerts, restart |
| `server.py` | API, database, cache, portfolio, alerts, access control |
| `desk/importer.py` | Reads bank and broker files (CSV, text, xlsx, HTML tables). No network, no database |
| `desk/xray.py`, `desk/sectors.json` | Fund holdings and sector classifications |
| `desk/nyse.py` | Exchange calendar |
| `english.py` | Headline translation |
| `desk/examples.py` | The model portfolios and their funds |
| `dividends.py` | Who received which dividend. No network, no database |
| `desk/since.py` | What changed between two snapshots of the portfolio. No network, no database |
| `desk/marks.py` | Events drawn on the price chart. No network, no database |
| `volatility.py` | Implied and real volatility from prices. No network, no database |
| `tests/` | `python -m unittest discover tests` |
| `desk/live.py` | `Hub`: one Yahoo stream shared by every open page, plus fallback polling |
| `desk/research.py` | News sources, screener, market map, large holders |
| `updater.py` | Download, check, install and roll back versions |
| `windows/setup_phone.py`, `CONNECT PHONE.bat` | Publish the app inside the user's Tailscale network |
| `INSTALL APP.bat`, `START.bat`, `windows/make_shortcut.py` | Windows installation and launchers |
| `static/app.js`, `style.css`, `index.html` | The whole interface |
| `static/welcome.html` | Startup screen, shown before the server is ready |
| `requirements.txt`, `app-requirements.txt` | Locked Windows libraries with hashes |
| `windows/vendor/` | Small wheels installed offline |

## Portfolio import and examples

- `POST /api/import/read` understands a file and returns a preview. `POST /api/import/preview` shows the result without writing. `POST /api/import/apply` saves it, after a backup, in one transaction. Files stay in memory, never on disk.
- Columns are recognised by name in several languages (`FIELDS` in `desk/importer.py`). To support a new broker, add its column names there and a test with invented data.
- Saved operations are paired with those of a file when broker, symbol, date, side and quantity match, one to one. `importer.compare` then uses the execution ID (or order reference), account, time, total and fees. Different IDs or accounts mean different operations, one order ID can cover several fills, and doubtful pairs are listed in the preview with a suggestion the user can change. Identical rows inside one file are all kept.
- Writing inside `atomic()` updates positions in place: DuckDB cannot delete and insert the same primary key in one transaction.
- An example lives in `example_positions`, and the `example` setting says which one is on screen. Pages read the table given by `shown()`; everything that writes uses `positions` and closes the example.
- Candle sizes: `CANDLES` in `server.py` and `FITS` in `static/app.js` must stay the same.

## Events on the chart

- `GET /api/events/{symbol}?kinds=` reads only the kinds that are switched on (`prefs.marks`). An event has a `day` in the exchange time zone and `at` only when the source gives a time.
- Markers sit on a hidden line series, so an event outside trading hours adds its own slot to the time axis instead of moving onto a candle.
- Yahoo gives earnings times by the hour, and only the latest headlines. SEC times come from each filing's header, so the first load is slow. Broker files state no time zone, so trades stay date only.

## Cash and other holdings

What has no market price lives in the `holdings` table, apart from `positions`, so imports and earlier versions never touch it. `valued("positions")` appends them as rows with `kind`, symbol `@<id>`, one unit of its currency each at price 1: only the exchange rate moves them. For `cash` and `deposit` the amount paid is the value when saved. `closed` rows are realised results: value zero, `result` in euro fixed when recorded (kept in `cost_eur`), left out of Since last visit. Only `other` and `closed` may be negative. Listed money market funds are ordinary positions, recognised by name (`MONEY_MARKET` in `desk/xray.py`).

## Since the last visit

- While someone uses a page, it calls `POST /api/visit` (at most every two minutes). The server saves the user's own positions, quotes, exchange rates and entries in `visits`; a gap longer than `awayAfter` starts a new row. Ten rows are kept, on this computer only. Emptying the portfolio deletes them.
- `GET /api/since` compares the end of the previous visit with now and records nothing.
- `desk/since.py` does the arithmetic: only the quantity held at both times is a gain or a loss. Tests are in `tests/test_since.py`.

## Dividends

- `dividend_data` reads ex-dates, amounts, splits and the next dates from Yahoo, cached for six hours. `dividend_report` builds the figures of a portfolio and converts them to euro at the ex-date rate.
- `dividends.py` rebuilds the shares held before each ex-date from `trades`. Shares that no purchase explains count only from the date in `holding_since`, set on `DIV`. Nothing is written to positions or trades.
- Yahoo adjusts amounts for splits, so recorded quantities are converted to today's shares first. Payment dates are known only for the latest dividend of some listings.
- The tax rate is the `dividendTax` preference. Tests are in `tests/test_dividends.py`.

## Implied volatility

- `volatility.py` inverts Black-76 on the middle of bid and ask. The forward price comes from calls and puts of the same strike, so dividends and rates need no estimate. Only options out of the money are used. Dates are joined in total variance to get a 30-day figure (`iv30`).
- Wide or missing quotes are left out. When there are no live quotes, trades of the last 12 hours are used and the figure is marked as estimated. With too few of either there is no figure.
- `option_source` decides whose options describe a security: its own, those of the same company in New York, or those of the index, gold or Bitcoin it follows (`volatility.follows`). The page always names the source.
- `iv_history` holds one reading a day for each symbol, saved by `keep_volatility` and whenever a page reads options with live quotes. The rank needs 60 readings (`LEAST_HISTORY`). Symbols with an official index (`GAUGE_OF`) use its past instead, and the index is compared only with itself.
- The expected move is the volatility times the square root of the time: about two chances out of three. Tests are in `tests/test_volatility.py`.

## Data sources

| Data | Source |
| --- | --- |
| Quotes, streaming, charts, screener | Yahoo Finance through yfinance (unofficial, can be throttled) |
| Options, VIX family | Yahoo Finance, options delayed about 15 minutes. None for European listings |
| VSTOXX, VDAX-NEW | Daily text files of STOXX |
| Company data | OpenBB with the yfinance provider |
| Filings, insider trades, holdings | SEC EDGAR through edgartools. SEC requires a contact email |
| News | RSS feeds listed in `desk/research.py` |
| Translation | Google Translate, with MyMemory as a reserve |

## Live prices

1. The page opens `/api/stream` with the visible symbols, the focused ones and the market map tiles.
2. `Hub` subscribes in this order: focus, priority funds, other visible symbols, tiles, up to 220 symbols.
3. Priority or focused symbols with no trade for 12 seconds are polled every 10 seconds. Others wait 45 and 30 seconds. At most three polls run each second.
4. Both the server and the page reject a tick older than the one they hold.
5. The page computes quote age from the time of the trade, never from arrival time. Symbols ending in `=F` are always marked `DLY`.

## Local data

`%LOCALAPPDATA%\DeskTerminal` holds the private Python (`env`, `python`), `data`, `previous` (backup of the last update), `update.json` and `app.log`.
`data` holds `desk.duckdb` (positions, trades, watchlist, alerts, settings, caches), `welcome.json` and `phone.json`.
`seed.json` in the program folder is an optional personal starting list. It is ignored by Git and never touched by updates.

## Preferences

The page sends its preferences to `/api/ui`, which merges them into one JSON value in `settings`.
New preferences need a default in `DEFAULTS` (`static/app.js`). `quoteLayout` marks the one-time 2.3.0 migration.

### Home and navigation

- `home` is the desktop start page. `phoneHome` accepts a page code, `board`, `desktop` or `last`. On upgrade, the old `phonePrices` flag maps to `board` or `desktop`. A saved `home` always wins on desktop. New profiles use `HOME` on both screens. Keep the CSS and JS media queries in sync. Phone mode applies up to 820 px wide and also on coarse pointers up to 980 px wide and 520 px tall for landscape phones.
- `desktopCards`, `phoneCards`, `desktopOff` and `phoneOff` store order and hidden sections. With no saved order, phone puts movers after the session clock and before ETFs. Desktop puts ETFs first. Explicit orders take precedence. Both layouts live in the same settings row. `savePrefs` queues changes against the last successful snapshot. The server merges each patch under `db_lock`. Windows already open read other devices’ edits on reload. For simultaneous edits to one key, the last write wins.
- `groupMenu` groups visible pages by the first occurrence in the saved order. The symbol button opens the same Stock directory. The three dots on a Home mover pass its symbol to the directory without changing state. Choosing a page starts inspection with that page code. The row itself selects the symbol and opens its chart. Only pages with `FN[k].sym` follow temporary inspection. `primary` holds the original symbol while `state.symbol` drives the displayed page. Temporary navigation skips the local state write. Leaving stock pages restores the primary selection.
- `showHome` uses the portfolio totals and stream, board rows, news feed, `/api/movers` and `/api/nyse`. ETF and watchlist subscriptions also work with the matching price group hidden. The first eight watchlist entries and first five headlines are available. Home shows three rows per ranking on phones and five on desktop. MOV keeps the full rankings. Each Yahoo ranking has its own two-minute cache. A failed ranking returns no rows and total failure returns 502.
- `tradingPhase` derives a [23/5 US equities reference schedule](https://www.nasdaq.com/23-5-trading) from New York session timestamps. The overnight phase starts seven hours before the 04:00 pre-market. Regular trading starts at 09:30. A normal session closes at 16:00 with extended trading until 20:00. A one-hour pause appears only between adjacent sessions. The NYSE calendar supplies holidays and short days (13:00 and 17:00). The previous trading day anchors the closed interval. Broker access, venue exceptions and halts cannot be inferred from this schedule.

## Security

- The server listens only on the local machine, checks the `Host` header and requires the `X-Desk` header on the API.
- Phone access also requires the Tailscale host and login saved in `phone.json`.
- A content security policy allows only the app's own scripts. The SQL page accepts only `SELECT`, and DuckDB external access is off.

## Updates

**The app follows the `main` branch, not GitHub Releases.** At each start `updater.py`:

1. reads `VERSION` from `main` and continues only if it is higher than the installed one;
2. downloads the `main` ZIP, refuses unsafe paths, missing core files and Python syntax errors, and checks that the version matches;
3. backs up the files it changes, installs, and reinstalls libraries if their lists changed;
4. restarts. If the new version does not start, the next opening restores the previous one and that version is never tried again.

Consequences: anything merged into `main` with a higher `VERSION` reaches users at their next start. The repository must stay public for updates to work. Files deleted from the repository stay in users' folders. Names starting with a dot are not installed.
Releases are for first installations and history.
