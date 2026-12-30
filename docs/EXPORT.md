# Export file

**Export portfolio** (page `PORT`) saves `desk-terminal-export-YYYY-MM-DD.json`: UTF-8 JSON that does not depend on the database. It holds the user's real data and must never be committed.

```json
{
  "format": "desk-terminal-export",
  "version": 1,
  "app_version": "2.13.0",
  "exported_at": "2026-12-26T10:00:00+01:00",
  "data": { "positions": [], "trades": [], "watchlist": [], "holding_since": [], "holdings": [], "alerts": [], "isins": [] },
  "preferences": {},
  "drawings": {}
}
```

A reader must check `format`, require a supported positive integer `version`, refuse a newer version and ignore unknown keys. `version` changes only when an existing field changes meaning or disappears; new fields and tables do not change it.

**Import export file** on the same page reads this file back (`/api/export/restore`): it replaces every `data` table with the file's one, lays the file's preferences over the current ones and gives rows new ids. A file with `drawings` replaces all of them; a file without (made before 2.27.0) leaves them as they are. All seven version-1 tables must be present (empty lists are valid). A failed import changes nothing. The last safety copy can be swapped with the current portfolio, alerts, matches and preferences using the portfolio restore control. Older portfolio-only safety copies remain readable and keep their original restore behavior. A current portfolio that fails the complete-file validation is not replaced, because its complete safety copy could not be restored. Numeric IDs are regenerated on every complete replacement.

## Conventions

- Dates are `YYYY-MM-DD`. Times in `fired` are seconds since 1970 (UTC).
- Money fields ending in `_eur` are euro. Numbers are not rounded. A missing value is `null`.
- `symbol` is the Yahoo Finance symbol, except for certificates typed by hand.
- Every `data` table is a list of objects, possibly empty.

## Tables

`positions`, one per platform and symbol (the pair is unique):

| Field | Meaning |
| --- | --- |
| `platform`, `symbol`, `name` | Where it is held and what it is |
| `quantity` | Units held now |
| `cost_eur` | Total paid for them |
| `manual_price_eur`, `manual_date` | Price typed by hand and its date, or `null` when the price is live |
| `turbo_symbol`, `turbo_side`, `turbo_ratio`, `turbo_start` | A certificate that follows an underlying: its symbol, 1 long or -1 short, the ratio, and the underlying price (in its own currency) when `manual_price_eur` was typed. The estimate is `manual_price_eur + side * (underlying - turbo_start) * ratio * euro_per_unit`, never below zero |

`positions` already include the effect of `trades`. Restore both as they are; do not replay the trades.

`trades`: `id`, `platform`, `symbol`, `name`, `date`, `side` (`buy` or `sell`), `quantity`, `amount_eur` (paid or received), `cost_eur` (cost added by a purchase or removed by a sale, so a sale gained `amount_eur - cost_eur`), `currency` and `amount` (as entered), `ref`, `account`, `at_time` (from broker files, used to skip duplicates).

`holdings`, what has no market price: `id`, `platform`, `name`, `kind` (`cash`, `money`, `deposit`, `bond`, `pension`, `other`, `closed`), `currency`, `amount` (value now in `currency`; for `closed` the result), `cost_eur` (paid; for `closed` the realised result in euro, and the value is zero), `updated`. Only `other` and `closed` may be negative.

`holding_since`: `platform`, `symbol`, `since`. The date from which shares without a recorded purchase receive dividends.

`watchlist`: `symbol`, `name`, `pos` (order).

`alerts`: `id`, `symbol`, `name`, `kind` (`above` and `below` a price, `move` a day change in percent), `level`, `note`, `fired`, `fired_price`, `seen`.

`isins`: `isin`, `symbol`, as matched during file imports.

## Preferences

The stored preferences object of the page, including own names (`names`) and the dividend tax (`dividendTax`). Keys never changed by the user may be absent: see `DEFAULTS` in `static/app.js`.

## Drawings

Lines and boxes drawn on the price chart, listed by symbol. Each has `type` (`line` or `rect`), two points `a` and `b` as `[seconds since 1970, price in the currency of the quote]`, `color` and `opacity`. Absent in files from before 2.27.0.

## Left out

Downloaded data (prices, fund contents, filings, translations), the snapshots behind "Since last visit", example portfolios, the safety copies made before an import, the e-mail used for the SEC and the phone address.
