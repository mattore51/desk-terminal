# Desk Terminal user guide

[Install Desk Terminal](../README.md#quick-start) · [Plain-text guide](guide.txt) · [What's new](CHANGELOG.md)

Open the desktop shortcut for the app window or run `START.bat` for the browser version. Press `/` to focus the search box, type a symbol, a company name or a page code, then press Enter. Use **Customize** at the top left to change the opening page, clocks, menu, columns, charts and news sources.

## Your portfolio

- Open `PORT` to enter purchases and sales by hand or import a CSV, Excel (.xlsx) or text file. Check the preview and resolve possible duplicates before saving. `IMPH` explains how to prepare a statement.
- To explore without adding holdings, open an example portfolio. Choose 1, 5 or 10 years to see how an initial €10,000 would have changed. **Back to my portfolio** closes the example.
- Use `PIE` to see which companies and sectors your funds hold. `DIV` shows received, announced and estimated dividends. `SINC` separates market moves from currency effects and your own transactions.
- Choose **Export portfolio** on `PORT` to save a [portfolio export](EXPORT.md). The file contains your actual amounts even when the eye button hides them on screen. Keep it private.

## Markets and research

| Area | Page codes |
| --- | --- |
| Markets | `MON` live wall, `HEAT` market map, `MOV` movers, `HOUR` NYSE hours, `ECO` calendar |
| News | `NEWS` headlines by topic and source, `CN` company news. **Only with a ticker** keeps the headlines about your symbols; add your own words in Customize > News column |
| Charts | `GP` candles from one minute to one month, with a ruler, lines and boxes, indicators (moving averages, Bollinger, Donchian, Keltner, Supertrend, SAR, Ichimoku, VWAP, volume, RSI, MACD, Stochastic, ATR, ADX, OBV, CCI, MFI, Williams %R), `COMP` comparison across companies, and a Market insight on `GP` (recent price, results, events and headlines) |
| Volatility | `VOL` indices and tracked holdings, `IV` implied volatility and expected ranges |
| Companies | `DES` profile, `FA` financial statements, `CF` SEC filings, `INS` insider trades |
| Research | `SRCH` search, `SCR` screener, `RULE` decline from the high (60% at first, you choose it), `HOLD` large holders |
| Tools | `ALRT` price alerts, `SQL` read-only queries, `HELP` page directory |

In **Customize > Events on the price chart**, enable **My trades**, **Earnings**, **Filings** or **News** to mark events on `GP`. Select a mark to see its source.

**STREAM** describes the connection. A trade can still be old, especially outside market hours. **DLY** marks delayed futures. Commodity funds show the USD price of one share, which can move differently from spot prices or futures. If Yahoo limits requests, wait a minute before reloading the market map or screener.

## Phone access

1. Install [Tailscale](https://tailscale.com/download) on your PC and phone and sign in to both with the same account.
2. Run `CONNECT PHONE.bat` on your PC and follow the instructions to scan the QR code.
3. Keep the computer on and Desk Terminal open. The phone uses the same portfolio and preferences as the desktop.

Minimise the desktop window to keep alerts and phone access active. Closing it stops the terminal.

## Data and privacy

Your portfolio, watchlist and preferences live in `%LOCALAPPDATA%\DeskTerminal\data`. Import a new file to reflect later trades. The app does not connect to your broker.

Market data providers receive requests for the symbols you view. Foreign headlines go to a translation service. SEC.gov requires a contact email to read filings and receives it when you use those features. See [data sources](ARCHITECTURE.md#data-sources) for details.

## For developers

Start with [AGENTS.md](../AGENTS.md), then read the [handoff](HANDOFF.md), [roadmap](ROADMAP.md) and [architecture](ARCHITECTURE.md). The [changelog](CHANGELOG.md) covers released features.
