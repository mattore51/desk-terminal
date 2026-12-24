# Handoff

Last updated: 2026-12-24, by Claude.

## Status
`main` holds 2.3.0 (merge commit `9bb2f97`), which installed copies already receive.
2.4.0 is ready on the branch `claude/import-examples-candles` and **waits for the owner's approval**. Merging it into `main` sends it to every installed copy.
No GitHub Release exists yet: GitHub refused it from Claude's session, so the owner publishes it by hand. Until then the download link in `README.md` does not work.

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
1. After the owner's approval, merge 2.4.0, build the Windows package and let the owner publish the release.
2. The owner opens the app on Windows and checks the window, the import and the phone.
