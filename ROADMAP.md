# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Confirm 2.4.0 on the owner's Windows computer and phone (see `HANDOFF.md`).

## Next
- Social Radar: consolidate the social-monitoring idea from matStock and retire the separate NewsTape idea; use authorized social sources, separate mention and sentiment metrics. See [Social Radar specification](SOCIAL_RADAR.md). Free pilot first implemented in draft PR #17 (Tradestie + Bluesky; opt-in, no release), now reconciled onto 2.17.0 in a separate draft branch. Validate sample quality across five market sessions, resolve ticker identity, assess directional-classifier accuracy, and gate paid sources on explicit owner budget approval.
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
