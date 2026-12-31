# Changelog

Newest first. The version number lives in `VERSION` and must be `MAJOR.MINOR.PATCH`.

## Unreleased

### Android build 17

PORT now offers optional one-way GitHub sync for private portfolio CSVs. It keeps local alerts and watchlists, saves a safety copy and pauses when managed rows have changed locally. The first connection requires review. Windows remains at 2.30.0.

### Android updates

Stable build 16 checks GitHub daily while open and downloads verified updates on unmetered networks. The user decides when to install. Each update saves a validated portfolio export first. Customize, General, Version lets the user check now or save a backup outside the app.

### Security
- In the Android app, TradingView's chart was a frame of the terminal's own page. Android lets every frame of a page call the app's native functions, so TradingView's page could have used them (save file prompt, clipboard, notification prompt and others). The chart now opens on a screen of its own that has no access to them, and the app refuses any outside page beside its own. The computer is unchanged.

### Changed
- In the Android app, TradingView opens full screen from the Chart page and Back returns to the Desk Terminal chart. An imported preference for TradingView no longer changes the Chart page there.

### Fixed
- In the Android app, a headline with a long list of tickers no longer makes the News page slide sideways.

Private Test 15 used versionCode 15. The welcome screen and news widget now read cached files on Android 7 without requiring Android 8 file APIs.

## 2.30.0 - 2026-12-30

### Added
- **TradingView chart as a second choice** on the Chart page: press Desk Terminal or TradingView above the chart, one or the other. It follows the symbol you open or search. The Desk Terminal chart stays the starting one. TradingView prices are delayed 15 minutes or more, and for Milan, Xetra and Switzerland its free chart has end-of-day prices only. Where it does not carry a symbol (London, Tokyo, VIX and others) the Desk Terminal chart is shown instead. Break-even line, indicators and saved drawings are on the Desk Terminal chart only. TradingView can see which symbol its chart shows.
- In the Android app, **price alerts** arrive as phone notifications, also when the app is closed (checked about every 15 minutes).
- In the Android app, **news notifications** for the shares you choose. Off until you switch them on in Customize > News and widget, also reached from the `NEWS` page.
- The news widget follows "Only with a ticker" and counts the tickers it has no room for.

### Changed
- In the Android app, the `GP` chart sits right under the price, so it is on screen at once; period, candle, indicators and chart view are below it.
- In the Android app, the strips behind the phone's own bars take the colour of the theme.

### Fixed
- In the Android app with Gold and black, the words on a chosen button can be read.
- Fixed a pause when leaving the phone menu for Help or another page. Incoming quotes could create hundreds of copies of the hidden ticker.
- More and the grouped All menu now open one category at a time. Help has a direct shortcut and a compact guide with tappable examples.
- The phone builds the Prices list and requests its weekly or monthly charts when you open it. Live quotes still update. Android keeps its bottom tabs in landscape and Back returns to the previous page after opening Help from More.

## 2.29.0 - 2026-12-30

### Changed
- **Gold and black is the new starting theme**: a dark screen with a gold ribbon of threads rising from the bottom, solid menus and side panels. If you were on Blue, the old starting theme, the app moves to Gold and black once. Blue is still in Customize > General > Theme, and stays if you pick it. Amber is not touched.

### Added
- **Background brightness** in Customize > General, from Full down to Off, for anyone who finds the background distracting.

## 2.28.2 - 2026-12-29

### Fixed
- **Import export file** also brings back the lines and boxes drawn on the price charts, and undoing an import restores the previous ones. A file made before 2.27.0 leaves the drawings as they are.

## 2.28.1 - 2026-12-29

### Fixed
- Pinning Desk Terminal to the Windows taskbar showed Python's picture and name. The window and the shortcuts now say they are Desk Terminal. If you already pinned the Python icon, unpin it and pin the open window again.

## 2.28.0 - 2026-12-29

### Changed
- **The menu is grouped** into Portfolio, Markets, Company, News & research and More. On a wide window it sits beside the search box, so the two rows it used are free for the page. Customize > Menu brings back one button for each page.

### Added
- **Back button** next to Customize (the browser's and phone's own back work too). It returns to the previous page at the place you left it.
- A button at the top **tucks away the menu row and the ticker**; point at the thin line under the top bar to see them.

## 2.27.0 - 2026-12-29

### Added
- **Draw** on the `GP` chart: a ruler that measures price change, percentage, candles and time, and trend lines and boxes with your choice of colour and opacity. They are saved for each symbol on the computer, so the phone shows them too, and are included in the portfolio export.
- The Android app opens with the same start screen as the computer, with your greeting and name (Customize > General).
- The app's bottom bar is Portfolio, News, Chart, Market map and More, and you can choose its four buttons in Customize > General. The breakdown sits next to the positions under Portfolio; Prices is in More.
- The Android app has a **Home** page: your portfolio, the US market hours, the day's movers, the main indices, headlines and your watchlist. Open it from More, or choose it as the first page in Customize > Home, where you also pick and order its sections. New installations open it; an existing installation keeps its first page. The computer has no Home page.
- In the Android app, the start screen splits into gold armour plates that slide apart, up and down or to the sides, chosen at random.
- A company page opened from More asks which company. From the chart, its tabs keep the company on screen.
- The app shows the last prices, portfolio and headlines at once, marked with their time, while it updates them.
- A first version of the Android app (`android/`), which runs the terminal on the phone with no computer.
- In the Android app, a layout made for a phone: a bar with the name of the page, search, hide amounts, refresh and Customize; buttons with icons at the bottom; the portfolio total in the middle with what it is made of; positions as a list; company pages as tabs under the price. The computer and Tailscale layouts do not change.
- A new Android app icon in the app's blue, drawn to fit the shape the phone gives it.
- In the Android app, a **News widget** for the Home screen that can be stretched up to the whole screen and scrolls. It follows the sources you switched on; Customize > News and widget chooses which headlines and how large the text is. The shares a headline names are underlined tags, amber on the blue theme and blue on the amber theme, and the newest headline is larger.
- **Import export file** on the portfolio page replaces the data with a file saved by Export portfolio, after a confirmation. A complete safety copy of the previous data is made first, and the import is applied as a whole or not at all. A file that lacks one of the seven tables is refused.

### Changed
- News arrives after a few seconds with the sources that have answered; slower ones are added at the next refresh.
- On narrow screens the hidden news column is no longer downloaded.
- The `GP` chart glides on when you let go while dragging, and the mouse wheel zooms smoothly.

## 2.26.0 - 2026-12-29

### Added
- **Your break-even** on `GP` and `MON`: a yellow line at the price where a share you hold gets back what it cost you in euro, at today's exchange rate, with an arrow on each day you bought or sold. It is off while your amounts are hidden, and can be switched off in "Chart view" or Customize.
- **Chart view** next to Indicators: chart height (Standard, Large, Extra tall), the news column beside the chart, and the break-even line.

### Changed
- The price chart is taller by default on a computer and a phone, and Market insight sits under it. On a computer the news column is hidden on `GP` until you switch it on in "Chart view".
- Changing period, candle or share no longer redraws the whole chart page.

## 2.25.0 - 2026-12-29

### Added
- **Better tickers on the news.** A headline gets a symbol of your portfolio or watchlist when it, or the first lines of the article, name the symbol, the company, a well-known brand or a person who leads it. One headline can carry several. It now also works on news search and company news.
- **Only with a ticker**, a switch in the News column and on the `NEWS` page that hides the other headlines. Off until you press it.
- **Customize > News column** shows what is recognised for each symbol and takes your own extra words.

## 2.24.0 - 2026-12-29

### Added
- **More indicators** on `GP`. On the price: Donchian and Keltner channels, Supertrend, parabolic SAR and Ichimoku Cloud (the spans are drawn ahead of the last candle). In their own panel: Stochastic, ATR, ADX with +DI and -DI, OBV, CCI, Money Flow Index and Williams %R. The add menu is split into "On the price" and "In their own panel".
- Indicators that use volume (VWAP, OBV, MFI) have nothing to show before the market opens, because no volume is published then.

## 2.23.0 - 2026-12-29

### Added
- **Indicators** on `GP`: moving averages (SMA, EMA), Bollinger Bands, VWAP, volume, RSI and MACD, also on minute and hour candles. Add and remove them from the button next to the candle size, and choose period, colour and thickness. RSI and MACD have their own panel under the price. The choice is saved and shared by the computer and the phone. The chart starts as before: volume, and the 50 and 200 averages on daily, weekly and monthly candles.
- A link to tradingview.com under the chart and in Customize, as the licence of the chart library asks.

## 2.22.0 - 2026-12-29

### Changed
- Desktop window: the welcome screen no longer just disappears. It is cut into gold columns that open from the centre to the sides like a stage curtain, and the prices sweep in as they are uncovered. Click or press a key to skip it. It is off when Windows animations are turned off. Phones and browsers are unchanged.

## 2.21.0 - 2026-12-29

### Added
- The −60% rule is now your own line: choose any percentage from 1 to 99 on `RULE`, under a daily chart or in Customize. It changes the line on the price charts, the `RULE` table and new rule alerts, and is shared by the computer and the phone. It stays at 60% until you change it; alerts already set keep their level.

### Fixed
- On `RULE`, the bar of a share already below the line was invisible.

## 2.20.0 - 2026-12-29

### Added
- **Market insight** on the chart page: a short comment under the price (change over a month and a year against the market, latest results against expectations, next results date). **More** adds the latest company event, the analyst target, the next ex-dividend date, the biggest day of the month and recent headlines. Built from free Yahoo Finance and Google News data, without AI or a key. Switch it off in Customize > General > Parts of the screen.

## 2.19.0 - 2026-12-28

### Changed
- Pressing something on an open page (period, candle size, group, another symbol) keeps the page on screen and updates it when the new figures arrive, instead of blanking it.
- Desktop: price, change over the period, with dividends and day change sit in labelled columns under the company name.
- Chart period and candle size are two dropdown menus instead of rows of buttons.
- The change over the chosen period is larger: the percentage with an arrow, then the amount.
- The event buttons left the chart page. The marks are still available in Customize > Events on the price chart, and stay on for anyone who had enabled them.

## 2.17.0 - 2026-12-27

### Changed

- Ticker symbols stand out: underlined, amber on the blue theme and blue on the amber theme (news, board, tape, wall, search).
- News sources and section headings have their own colour, so they no longer look like tickers.

## 2.16.0 - 2026-12-27

### Added
- `IMPH`, Import help: how to prepare a file from a bank or broker, and a prompt to copy into an AI assistant that turns statements into a file the app reads. Also linked from the import box on `PORT`.

### Changed
- The red dividend warnings on `PORT` and `DIV` are now one closed box, grouped by what to do: missing purchase date, no answer from Yahoo, no dividend history.

### Fixed
- Turbos, certificates and listings without a price history no longer count as a failed reading of the dividends.

## 2.15.1 - 2026-12-26

### Changed
- New blue icon for the Windows app, the browser tab and the phone's home screen. Shortcuts made by an earlier version change by themselves at the first start; a picture you chose yourself is kept.

## 2.15.0 - 2026-12-26

### Added
- `VOL`, the volatility of the markets: VIX, VXN, VSTOXX, VDAX-NEW, gold, oil, bonds, VVIX and SKEW against their last year, the VIX further ahead, and a table with every share and fund you hold or watch.
- `IV`, the implied volatility of one share, fund or index: the expected range for the next 30 days on the price chart, expected against real movement, and the figures by expiry date and by strike price. A summary is on `DES`.
- The figures are worked out from option prices on Yahoo Finance, delayed about 15 minutes. European shares use the options of the same company in New York when there are any. Funds on well known indices, gold and Bitcoin use the options of what they follow. Everything else shows only its real volatility.
- The terminal saves one reading a day for each share you follow, because nobody gives that history for free. After 60 days it can say whether today is high or low. Customize, Volatility switches this off and chooses the indices.

## 2.14.0 - 2026-12-26

### Added
- Events on the chart: your own trades, earnings results, SEC filings and company news as marks in `GP`. All off until you switch them on, above the chart or in Customize > General. Press a mark to read what happened, when, and from which source.
- An event after the close keeps its own place at its real time. A record with only a date, such as a trade, is never given a time: candles shorter than a day list it under the chart.

## 2.13.0 - 2026-12-26

### Added
- An **Export portfolio** button on the portfolio page saves one file with everything you entered: positions, purchases and sales, cash and other holdings, closed results, watchlist, alerts and preferences. The format is described in `EXPORT.md`. The file holds real amounts, so keep it private.

## 2.12.0 - 2026-12-25

### Changed
- New blue colour theme: white symbols, blue accents and a tinted band over each group of prices. The old look is in Customize, General, Colours.
- Under each symbol in the prices column there is now the name (or the symbol under the name) instead of the age of the price. Delayed futures still say DLY. The age is back with Customize, Prices column, Line underneath.

### Added
- Customize, Names: your own short code and name for anything you follow.
- A security known only by its ISIN shows the code of what it follows with an asterisk, such as BTC* or NVDA*, when the terminal knows it.

## 2.11.0 - 2026-12-25

### Added
- "Other" holdings, for derivatives and whatever cannot be priced automatically, may be below zero.
- "Closed gain or loss" records a finished turbo, future or other derivative. It is listed apart, leaves the value unchanged and counts in the total gain.

## 2.10.0 - 2026-12-25

### Added
- Cash, money market funds, deposit accounts, bonds, pension funds and other holdings can be written on the portfolio page, in any of the listed currencies. They count in the totals, in the breakdown and in Since last visit, and the eye button hides them.
- The portfolio shows how much of the total is cash and money market. Money market funds with live prices are recognised by name and listed as such in the breakdown.

## 2.9.0 - 2026-12-25

### Changed
- The famous example portfolios can be seen as invested 1, 5 or 10 years ago (it was one year only). Each starts with €10,000 (it was $10,000). World bonds and commodities use a similar older fund for dates before the usual one existed.

## 2.8.0 - 2026-12-25

### Added
- An eye button at the top, next to Customize, hides your own amounts: values, costs, gains, dividends received and quantities show as `*****`. Market prices, percentages and charts stay. The same switch is in Customize > General. The choice is kept and, being a preference, applies to the computer and to the phone when they are opened.

## 2.7.0 - 2026-12-25

### Added
- Dividends. A new page, `DIV`, shows what each position received, what is announced and still to come, and what to expect per year, worked out from the shares held before each ex-date.
- The portfolio has a Dividends column and a total with dividends and sales, with the sum written out.
- The company page shows the dividends of any share or fund; the chart shows the change with dividends; Since last visit says how much went ex while you were away.
- Customize > General sets the tax withheld on dividends (0 at first, so amounts are before tax).

Positions without recorded purchases need a "held since" date on `DIV`. Dividends come from Yahoo Finance and are counted on the ex-date, not on the day the money arrives. An announced amount that Yahoo does not send is estimated and marked.

## 2.5.2 - 2026-12-25

### Added
- A **Details** button next to the name on the company pages opens a small panel without leaving the page: the main figures (market value in euro), the share held by insiders and institutions and the largest institutions and funds. For a fund or ETF it shows its ten largest holdings instead. It can be hidden in Customize > General.

## 2.5.1 - 2026-12-24

### Fixed
- On the chart page the change under the price always showed the day's, whatever period was picked. It now follows the period (5D, 1M, 6M, YTD, 1Y, 5Y, MAX), measured from the close before it, with the day's change kept on the line below. LIVE and 1D are unchanged. Dividends are not counted.
- 1M with one-day candles opened zoomed on a single candle.

## 2.5.0 - 2026-12-24

### Added
- `SINC`, Since last visit: the three positions that added and took away the most, in euro, the effect of exchange rates, and your own purchases and sales apart. A purchase is never counted as a gain, and positions without a quote are named.
- Customize > General sets after how long away a new visit starts (30 minutes at first). It can also be chosen as the first page. The first page you already have is not changed.

## 2.4.1 - 2026-12-24

### Fixed
- A purchase was left out when another export already held one with the same broker, symbol, day, side and quantity. Execution ID or order reference, account, time, total and fees now tell them apart.
- An import is saved as a whole or not at all.

### Changed
- Importing a file takes two steps: **Check the result** shows the quantity and cost of each instrument before and after, and the operations that may already be saved, each with a reason and the choice Keep both or Skip.
- Operations saved by earlier versions have no reference, so reading an old file again lists them as possibly saved, with Skip suggested.

## 2.4.0 - 2026-12-24

### Added
- Import a portfolio from the file of a bank or broker: CSV, text, Excel (.xlsx) and the web pages that some banks call `.xls`. Operations or positions, column names in several languages, European and American numbers and dates, fees on their own row. Everything is shown before it is saved, and columns and symbols can be corrected.
- Reading the same file again adds only the new operations.
- Five example portfolios with $10,000 invested a year ago: Warren Buffett 90/10, Classic 60/40, Golden Butterfly, All Weather and Permanent Portfolio. They never touch the user's own positions.
- Candle size in `GP`: 1, 2, 5, 15 and 30 minutes, 1 and 4 hours, 1 day, 1 week, 1 month, or Auto as before.
- First automated tests, for the file reader.

### Changed
- An empty portfolio shows the file box and the examples first.

## 2.3.0 - 2026-12-24

Developed with ChatGPT, then compared, tested and published by Claude.

### Added
- Commodity funds and US index ETFs as the leading price groups and default ticker, with priority in the stream and in polling.
- More futures (natural gas, Brent, platinum, corn, wheat, soybeans), optional and marked `DLY`.
- Age of the last trade beside each quote, in the Prices column, the ticker and the live wall.
- 1D, 1W and 1M changes in the Prices column, and four mini chart styles for all groups or each group.
- My wall: up to 12 symbols side by side in `MON`, with a choice of columns.
- Live colours and flashes on the market map.
- Refresh button for the current page, quotes and headlines, limited to once every 20 seconds.
- Animated welcome screen with a custom phrase and name, and a startup reveal that respects reduced motion.
- Project documentation: README, ROADMAP, CHANGELOG, ARCHITECTURE, AGENTS and HANDOFF.

### Changed
- Phones open on Prices first. This can be switched off in Customize > General.
- Side columns are resized only while Customize is open, with a visible guide.
- On the first start after the update, the two new groups move to the top of the Prices column, and Futures, US indices, Europe & Asia and Rates & FX are switched off once. They can be switched on again. Other preferences, the watchlist, alerts and holdings are kept.
- The status label says STREAM instead of LIVE, because a connected feed can still carry old trades.

### Fixed
- Older prices no longer replace newer ones.
- The stream unsubscribes from symbols that are no longer shown, and closes its connection before opening a new one.

## 2.2.0 - 2026-12-24
- Seven source groups and 105 news sources. Only the main news is on by default.
- Everything in English, with foreign headlines translated.

## 2.1.0 - 2026-12-24
- Resizable side columns, custom ticker, 21 more news sources, Customize button at the top left.

## 2.0.1 - 2026-12-24
- Offer to reopen when newer files are in the program folder.

## 2.0.0 - 2026-12-24
- First version in this repository.
