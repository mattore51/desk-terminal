# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Android integration candidate on main 2.15.1: complete Gradle/ARM64 package, device or emulator and isolated data-upgrade verification before any approval or release. Keep Social Radar #17 independent until its monitoring pilot and integration checks are complete.
- Confirm 2.4.0 on the owner's Windows computer and phone (see `HANDOFF.md`).

## Next
- Android, right after the first full version, high priority: price alerts that ring while the app is closed. The owner counts this as very important for phone users. It needs a foreground service (or another background check), a notification permission and a look at battery use.
- More automated tests: updater, portfolio arithmetic, preference migration and stream ordering.
- A GitHub Actions check for Python and JavaScript syntax and the tests on each pull request.
- A Windows check of `INSTALL APP.bat` from a clean machine.

## Later
- Import of the old binary `.xls` format, the dividend rows of broker files, and futures.
- Clearer messages and fallbacks when Yahoo throttles the market map and the screener.
- Updates that remove files no longer used.
- Choose a license.

## Not planned
- Placing orders or storing broker logins.
- Cloud storage of personal portfolios.
