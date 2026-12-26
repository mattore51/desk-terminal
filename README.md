# Desk Terminal

A personal market terminal that runs on your own Windows computer, with a phone version.
Live prices, charts, news, company research and your portfolio in one window.

Current version: see [VERSION](VERSION). Changes: [CHANGELOG.md](CHANGELOG.md).

## Install

1. Open the [latest release](https://github.com/mattore51/desk-terminal/releases/latest) and download `DeskTerminal-<version>-Windows.zip`.
2. Extract it to a folder that you will keep, for example on the Desktop.
3. Double-click `INSTALL APP.bat` once. It downloads its own copy of Python and the libraries, which can take several minutes (about 1 GB on disk).
4. Open **Desk Terminal** from its Desktop icon. Right-click the taskbar icon to pin it.

`START.bat` runs the same terminal in the browser, without the app window.
Requirements: 64-bit Windows and an internet connection. The app starts with an empty portfolio.

## Features

| Area | What it does |
| --- | --- |
| Live prices | Yahoo Finance streaming, with polling for symbols that the stream leaves silent |
| Prices column | Commodity funds (UNG, USO, BNO, GLD, SLV, CPER, PPLT, DBA) and US index ETFs (SPY, QQQ, DIA, IWM) first. Futures and indices are optional |
| Quote freshness | Age of the last trade beside each symbol. `DLY` marks delayed futures |
| Portfolio | `PORT` purchases, sales, gains in euro; `PIE` companies and sectors inside your funds |
| Dividends | `DIV` received, announced and expected; a column and a total with dividends on `PORT`; history of any share on `DES` |
| Markets | `MON` live wall, `HEAT` market map, `MOV` movers, `HOUR` NYSE hours, `ECO` calendar |
| Volatility | `VOL` volatility indices and your own shares; `IV` implied volatility of one share, fund or index, with the expected range. A summary on `DES` |
| Companies | `GP` chart, `DES` profile, `FA` financials, `CN` news, `CF` SEC filings, `INS` insider trades |
| Research | `SRCH` search, `SCR` screener, `COMP` compare, `RULE` -60% rule, `HOLD` big holders, `SQL` read-only queries |
| News | More than 100 sources in groups. Foreign headlines are translated into English |
| Alerts | `ALRT` price alerts, with a blinking taskbar icon |
| Customize | First page, time zone, clocks, menu, columns, ticker, chart styles, news sources, welcome screen |
| Phone | The same terminal through your own Tailscale network |
| Updates | New versions install when the app opens, and are undone if they do not start |

## Use

- Type a company, a symbol or a function code in the search box and press Enter. Press `/` to reach it.
- **Portfolio:** open `PORT` and choose a CSV, Excel (.xlsx) or text file from your bank or broker, or add each purchase by hand. You check everything before it is added. Positions do not update from your brokers.
- **Export:** **Export portfolio** on `PORT` saves everything you entered in one file (format in [EXPORT.md](EXPORT.md)).
- **Examples:** with an empty portfolio, try one of five famous model portfolios with €10,000 invested 1, 5 or 10 years ago.
- **Charts:** in `GP`, choose the period and the candle size, from 1 minute to 1 month.
- **Events on the chart:** switch on marks for your trades, earnings, SEC filings and news, and press one to see its source.
- **Customize:** top left. Preferences are shared by the computer and the phone.
- **Phone:** install Tailscale on both devices with the same account, then run `CONNECT PHONE.bat` once. The computer must be on with Desk Terminal open.
- Closing the window stops everything, alerts included. Minimise it to keep them working.

[README.txt](README.txt) is the plain-text guide that ships with the app, with more detail on prices and settings.

## Your data

Everything personal stays on your computer in `%LOCALAPPDATA%\DeskTerminal\data`. None of it belongs in this repository.
Headlines in other languages are sent to a translation service. The email that SEC.gov requires is asked once and sent only there.

## Good to know

- Prices can be delayed 15 minutes or more on some exchanges. Do not use them to place orders.
- Yahoo sometimes refuses requests for a while. The market map and the screener then ask you to wait a minute.
- Fund prices are USD per share and are not spot or futures prices.

## Development

Read [AGENTS.md](AGENTS.md) first, then [HANDOFF.md](HANDOFF.md), [ROADMAP.md](ROADMAP.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

Built with OpenBB, edgartools, DuckDB, yfinance, FastAPI, pywebview, TradingView Lightweight Charts (Apache 2.0) and IBM Plex (OFL).
