# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Confirm 2.17.0 on the owner's Windows computer and phone (see `HANDOFF.md`).
- On a disposable phone profile, test a complete import, a rejected incomplete file, undo and redo, widget resize and an update signed with the same key.

## Next
- Android: try the price alert and news notifications on a real phone. If checks every 15 minutes are too slow, look at a foreground service (and its battery use).
- More automated tests: updater, portfolio arithmetic, preference migration and stream ordering.
- A Windows check of `INSTALL APP.bat` from a clean machine.

## Later
- Import of the old binary `.xls` format, the dividend rows of broker files, and futures.
- Clearer messages and fallbacks when Yahoo throttles the market map and the screener.
- Updates that remove files no longer used.
- Choose a license.

## Not planned
- Placing orders or storing broker logins.
- Hosting personal portfolios. Android can read a private GitHub repository selected by the user.
