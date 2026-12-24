DESK TERMINAL
A personal market terminal that runs on your own Windows computer, with a phone version.

INSTALL
Double-click INSTALL APP.bat once. It downloads about 300 MB and can take several minutes.
Then open Desk Terminal from its icon on the Desktop. Right-click the icon in the taskbar to pin it.
START.bat does the same in the browser, without the app window.
Closing the window stops everything, alerts included: minimise it to keep them working.

YOUR PORTFOLIO
The PORT page starts empty. Add each purchase or sale: what, how many, at what price, when.
Leave the price empty to use the market price of that day. The gain then follows live prices.
"Start from zero" empties everything and keeps a copy that can come back.

MAKE IT YOURS
Customize, at the top left: first page, time zone, clocks, menu, the two side columns, the ticker and the news sources.
Drag the edge of a side column to make it wider or narrower.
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
- The portfolio does not update from your brokers.
- Totals are in euro.
- PIE opens many popular UCITS funds completely. For the others Yahoo gives the ten largest holdings and the sectors, or nothing.
- Certificates have no free price feed. Type their price by hand on the PORT page.
- The first time you open SEC filings, the terminal asks for an email. It is sent only to SEC.gov, which requires it.
- News sources show headlines and links. The articles stay on their own sites, and some need a subscription.

BUILT WITH
OpenBB, edgartools, DuckDB, yfinance, FastAPI, pywebview, TradingView Lightweight Charts (Apache 2.0), IBM Plex (OFL).
