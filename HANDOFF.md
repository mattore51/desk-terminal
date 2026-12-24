# Handoff

Last updated: 2026-12-24, by Claude.

## Status
`main` holds 2.5.1. Version 2.6.0, events on the chart, is in pull request 4, updated with `main`: **do not merge it without the owner's approval.**
Tested on Linux: unit tests, desktop and phone width, update from 2.5.1 with positions and preferences kept, rollback. Not tested: Windows, the phone through Tailscale, SEC filing marks against the live SEC (no contact email; only a stand-in).

The latest GitHub Release is still not `v2.5.0`: Claude sessions get error 403 on releases, so the owner (or ChatGPT) publishes it on the merge commit `4d28b9b` with `DeskTerminal-2.5.0-Windows.zip`.

## 2.5.1
The change on the chart follows the picked period (pull request 5), approved by the owner on 2026-12-24. Pull request 4 (2.6.0) has `main` merged into it.

## Done in this session
- File import, example portfolios and candle size. See `CHANGELOG.md` and the import section of `ARCHITECTURE.md`.

## Tested on Linux, with Python 3.12 and live data
- `python -m unittest discover tests`.
- Invented files in the layouts of Scalable Capital, Trade Republic, Revolut and a US broker, a German list of positions, and two real exports of an Italian broker (not in the repository). Each was also read twice without duplicates.
- The five examples open and close without changing the user's positions.
- Candle sizes on a US share, a European fund and a cryptocurrency.
- All pages at desktop and phone width without script errors.
- A 2.3.0 installation updates to 2.4.0 and keeps `seed.json` and positions. Broken builds are refused or rolled back.

## Not tested
- The Windows window, installer, and choosing or dropping a file inside that window.
- The phone through Tailscale. Only the phone layout was checked.
- Real exports of other brokers.
- SEC pages, which need a contact email.

## Known issues
- Yahoo sometimes throttles the market map and the screener (error 502 with a message).
- Yahoo finds some funds by ISIN only on one exchange, such as Stuttgart. The symbol can be changed in the preview.
- Imports leave out dividends, futures and old binary `.xls` files. A split is not applied to past operations.
- Examples do not count dividends paid out by their funds.
- There is no license.

## Next steps
1. The owner publishes the release `v2.5.0`.
2. The owner reopens the app on Windows and checks the version, the import, `SINC` and the phone.
3. Then, one at a time: Windows update and rollback checks, event chart (2.6), sector radar (2.7), screener changes (2.8), portfolio history (2.9).
