DESK TERMINAL
A personal market terminal that runs on your own Windows computer, with a phone version.

INSTALL
Double-click INSTALL APP.bat once. It downloads about 300 MB and can take several minutes.
Then open Desk Terminal from its icon on the Desktop. Right-click the icon in the taskbar to pin it.
START.bat does the same in the browser, without the app window.
Closing the window stops everything, alerts included: minimise it to keep them working.

PRICES
Commodity funds and US index ETFs lead the Prices column and its default ticker.
On phones Prices opens first. Change this in Customize > General.
  UNG   US natural gas       USO   WTI crude oil       BNO   Brent crude oil
  GLD   Gold                 SLV   Silver              CPER  Copper
  PPLT  Platinum             DBA   Agriculture basket
  SPY   S&P 500              QQQ   Nasdaq 100          DIA   Dow Jones
  IWM   Russell 2000
All of these prices are USD per US-listed share. Funds can diverge from spot prices
and futures, especially across contract rolls. US gas follows a different market
from European TTF. Monitor changes rather than comparing absolute prices.
Use Futures (DLY) for delayed contracts or US indices for index levels and VIX.
Restore Europe & Asia and Rates & FX in Customize > Prices column > Groups.
These preferences are saved. Custom tickers, alerts and holdings keep their original symbols.
In MON, choose Commodity funds or US index ETFs to compare the charts.

Time beside a symbol is the age of the last reported trade in seconds, minutes,
hours or days. Green means up to 10 seconds, white under a minute, amber older
or delayed. A dash means unknown. DLY flags futures even if the feed is connected.
STREAM describes the connection. Quote age also depends on market activity,
session hours and the accuracy of the PC clock. Keep automatic time enabled.
Yahoo can throttle or delay the feed. A quiet or closed market may show an old
trade. The app checks snapshots when streaming is quiet and rejects older prices.
The US funds may be inactive while their underlying futures still trade.

YOUR PORTFOLIO
The PORT page starts empty. The quickest way to fill it is a file from your bank or broker:
download your operations or positions as CSV, Excel (.xlsx) or text, then press Choose a file.
A page shows what was understood. Correct it if needed, then add it. The file stays on this computer.
The same file can be read again later: only the new operations are added.
You can also add each purchase or sale by hand: what, how many, at what price, when.
Leave the price empty to use the market price of that day. The gain then follows live prices.
Cash, money market funds, deposits, bonds and pensions without a market price go in their own form on PORT.
Listed money market funds, such as XEON, are added as purchases and follow live prices.
DIV shows the dividends of your positions: received, announced and expected. Positions without recorded
purchases need the date since when you have held them. Set the tax withheld in Customize.
VOL shows how nervous the markets are and how far your shares are expected to move. IV shows one share, fund or index.
Option prices are delayed about 15 minutes. Most European shares have none for free: there you see only the real volatility.

Want to look around first? Try a famous portfolio, such as the Golden Butterfly, with EUR 10,000 invested a year ago.
Your own positions are not touched. "Back to my portfolio" closes the example.
"Start from zero" empties everything and keeps a copy that can come back.

MAKE IT YOURS
Customize, at the top left: first page, time zone, clocks, menu, the two side columns, the ticker and the news sources.
In Customize, drag the gold divider beside a column. Release to apply its width. Double-click to reset.
On startup, a soft shadow clears as prices and headlines arrive. Reduced motion skips the effect.
Under General, enter the welcome phrase and display name you want at the next desktop launch.
Choose Charts above the watchlist to change chart styles for all groups or each group individually.
1D uses intraday points and change from the previous close. 1W and 1M use daily closes and the latest quote.
When a reference date is not a trading day, the last available close on or before that date is used.
The latest price always stays in the Last price column. Hover for the symbol, units and reference.
In MON, enter up to 12 symbols separated by commas and click Show side by side to save My wall.
HEAT flashes when a new price changes. Symbols outside the stream use the periodic sector snapshot.
Use the refresh button next to search to reload the current view, quotes and headlines.
Repeated requests within 20 seconds reuse the recent refresh. Unavailable feeds keep their retry delay.
NEWS, Sources: switch each news source on or off. At the start only the main news is on.
Headlines in other languages are translated into English by Google Translate (MyMemory as a reserve), and their articles open translated.
Only the headlines are sent there, nothing about you or your portfolio.

UPDATES
If its GitHub repository is public, Desk Terminal installs new versions by itself each time it opens.
If the repository is private, new files are copied into this folder: a yellow bar then offers to reopen. Your data stays.
If a new version does not start, the previous one comes back at the next opening.

ON THE PHONE
Install Tailscale on the computer and the phone with the same account, then double-click CONNECT PHONE.bat once.
The phone works only while the computer is on and Desk Terminal is open. While it is open the computer does not go to sleep.
To disconnect the phone: run  tailscale serve reset  and delete phone.json in the data folder.

WHERE THINGS ARE
Programs and your data: %LOCALAPPDATA%\DeskTerminal
Your data only: %LOCALAPPDATA%\DeskTerminal\data
To uninstall, delete that folder and this one.

GOOD TO KNOW
- Prices stream from Yahoo Finance. Some exchanges send them 15 minutes late or more. Do not use them to place orders.
- The portfolio does not update from your brokers. Read a new file when you buy or sell.
- In GP, Events adds marks for your trades, earnings, filings and news. Press a mark to see its source.
- In GP choose the period and the size of each candle, from 1 minute to 1 month. Yahoo keeps 1-minute candles for a few days only.
- Totals are in euro.
- PIE opens many popular UCITS funds completely. For the others Yahoo gives the ten largest holdings and the sectors, or nothing.
- Certificates have no free price feed. Type their price by hand on the PORT page.
- The first time you open SEC filings, the terminal asks for an email. It is sent only to SEC.gov, which requires it.
- News sources show headlines and links. The articles stay on their own sites, and some need a subscription.

BUILT WITH
OpenBB, edgartools, DuckDB, yfinance, FastAPI, pywebview, TradingView Lightweight Charts (Apache 2.0), IBM Plex (OFL).
