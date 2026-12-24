# Changelog

Newest first. The version number lives in `VERSION` and must be `MAJOR.MINOR.PATCH`.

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
