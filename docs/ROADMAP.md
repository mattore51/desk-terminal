# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Confirm 2.17.0 on the owner's Windows computer and phone (see `HANDOFF.md`).
- On a disposable phone profile, test a complete import, a rejected incomplete file, undo and redo, widget resize and an update signed with the same key.

## Next
- Chart options on the phone (owner, 2026-12-31): a switch to hide the rule line, events that explain themselves, and the existing indicators where a thumb can find them. Investigation and two proposals in [CHART-OPTIONS-PROPOSAL.md](CHART-OPTIONS-PROPOSAL.md); the owner chooses before any code.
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
- Cloud storage of personal portfolios.
