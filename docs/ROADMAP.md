# Roadmap

Priorities, not promises. The owner decides what is built. Move finished items to `CHANGELOG.md`.

## Now
- Review the Home draft with the owner before merging or assigning a release version. See [handoff](HANDOFF.md#home-review).
  1. Check both first pages, existing preferences and the phone’s compact portfolio strip.
  2. Check the first three movers in portrait, rotate the phone and change the order under Edit Home. Reload to verify it.
  3. Compare tapping a mover with using its three dots. Check the two-column Stock menu, temporary company news and return to the original symbol.
  4. Check the timeline around the overnight transition, short days and holidays against the relevant venue.
  5. Bring the agreed behavior to the separate Android work and verify the preference round trip.

- Confirm 2.17.0 on the owner's Windows computer and phone (see `HANDOFF.md`).

## Next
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
