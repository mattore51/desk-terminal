# Desk Terminal

Track markets, research companies and follow your portfolio in euro from one window on your Windows PC. Your holdings and preferences stay on your computer.

**[Download for Windows](https://github.com/mattore51/desk-terminal/releases/latest)** · [Quick start](#quick-start) · [User guide](docs/README.md) · [Changelog](docs/CHANGELOG.md)

![Desk Terminal showing a six-month NVIDIA candlestick chart, volume, moving averages and a sidebar of commodity funds and US index ETFs](docs/images/desk-terminal.png)

## Quick start

You'll need 64-bit Windows, an internet connection and about 1 GB of free space.

1. Under **Assets** on the [latest release](https://github.com/mattore51/desk-terminal/releases/latest), download `DeskTerminal-<version>-Windows.zip`.
2. Extract the ZIP to a folder you plan to keep. Double-click `INSTALL APP.bat` once. Setup installs Python and the required libraries and may take several minutes.
3. Open **Desk Terminal** from your desktop. On startup, it checks GitHub and installs the [current version](VERSION) if the download is older.

**Try it without importing anything.** Press `/`, type `PORT` and press Enter. Choose **Golden Butterfly** and select **Try it** to explore a €10,000 example. Select **Back to my portfolio** when you're done.

## Find your way around

| To do this | Open |
| --- | --- |
| Follow up to 12 charts side by side or scan the market map | `MON` · `HEAT` |
| Explore a company, chart its price or read its filings | `DES` · `GP` · `CF` |
| Import a broker file and review each trade before saving | `PORT` · `IMPH` |
| Look inside your funds, check dividends or see what changed since your last visit | `PIE` · `DIV` · `SINC` |
| Compare volatility, set a price alert or browse headlines | `VOL` · `ALRT` · `NEWS` |

Quotes can be delayed by 15 minutes or more. Check the last trade time before interpreting a price. Desk Terminal is for research and tracking. It cannot place orders or sync trades with a broker.

## Documentation

- [User guide](docs/README.md) · [Phone access](docs/README.md#phone-access) · [Portfolio export](docs/EXPORT.md)
- [Architecture and data sources](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Development notes](docs/HANDOFF.md)

Built with OpenBB, edgartools, DuckDB, yfinance, FastAPI, pywebview, TradingView Lightweight Charts (Apache 2.0) and IBM Plex (OFL).
