# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Review the Android 2.17.0 transactional import candidate on a disposable phone profile: import, reject incomplete files, undo and redo, widget resize, and same key update. Keep VERSION unchanged.
- Confirm 2.17.0 on the owner's Windows computer and phone (see `HANDOFF.md`).

## Next
- Android, right after the first full version, high priority: price alerts that ring while the app is closed. The owner counts this as very important for phone users. It needs a foreground service (or another background check), a notification permission and a look at battery use.
- More automated tests: updater, portfolio arithmetic, preference migration and stream ordering.
- A Windows check of `INSTALL APP.bat` from a clean machine.

## Later
- Import of the old binary `.xls` format, the dividend rows of broker files, and futures.
- Clearer messages and fallbacks when Yahoo throttles the market map and the screener.
- Updates that remove files no longer used.
- Choose a license.

## Not planned
- Placing orders or storing broker logins.
- Cloud storage of personal portfolios.
