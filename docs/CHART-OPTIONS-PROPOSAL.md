# Chart options on the phone: proposal, not started

Asked by the owner on 2026-12-31, from a phone screenshot of `HG=F` (copper
future) on the 6M chart. Status: **to work on**. This file records what was
found in `main` at `bfa0b9b` and two ways to fix it. No code has changed, no
`VERSION` change, nothing to merge until the owner picks one.

## What the owner saw

- The orange rule line (default −60% from the all-time high) sits far below
  the candles, stretches the price scale and squashes the chart. There is no
  way to switch it off from the phone chart, and on a future it means little.
- Under the chart there is a "Candles and events" fold. The event buttons
  (My trades, Earnings, Filings, News) seem to change nothing.
- There is no obvious place on the phone to add Bollinger Bands or a single
  moving average. Chart customisation should live in that fold.

## What is actually in main today

1. **The rule line cannot be hidden.** `static/app.js` always draws it on
   non-intraday charts (`createPriceLine` with `ruleName()`). The percentage
   is editable (1 to 99, `prefs.ruleDrop`, under a daily chart, on `RULE` and
   in Customize), but there is no on/off preference. Unlike the break-even
   line, it has no autoscale guard, so a distant line flattens the candles,
   exactly as in the screenshot.
2. **Events work, but are empty for a future and hard to discover.** The
   backend is `desk/marks.py` plus `/api/events/{symbol}`: trades from the
   owner's entries, earnings from Yahoo, SEC filings, and the latest company
   news only. For `HG=F` the first three are legitimately empty and news
   covers only recent headlines, so switching them on shows nothing and gives
   no feedback. Since 2.19.0 the buttons are not on the chart page at all,
   only in Customize > Events on the price chart, all off by default
   (`prefs.marks`). Markers are small circles on a rail under the candles.
3. **Indicators already exist, including Bollinger Bands.** Since 2.23.0 and
   2.24.0: SMA, EMA, Bollinger Bands, VWAP, volume, RSI, MACD and more, added
   and removed from the "Indicators (n)" button in the chart toolbar, with
   period, colour and thickness, saved in `prefs.indicators`. The problem is
   finding them on the phone, not building them.
4. **The phone chart tidy-up is dead code.** `static/phone.js` looks for
   `.bar[aria-label="Time range"]` and `.bar.sizes` to move the periods under
   the chart and fold candles and events away. `static/app.js` no longer
   emits either (period and candle are dropdowns since 2.19.0), so that block
   silently does nothing on current `main`. The screenshot therefore comes
   from a build whose chart controls differ from `main`: before implementing,
   check which build the phone is running and reconcile, so the fix lands on
   the code the owner actually uses.

## Proposal A, recommended: one "Chart options" fold on the phone

Rename the fold to **Chart options** and put every chart choice in it, in
this order: candle size; indicators (the existing panel, so Bollinger Bands
and single SMA/EMA are one tap away); rule line on/off with its percentage;
break-even line on/off; events. On the computer the same controls stay where
they are, plus the rule line switch in Chart view and Customize.

- New preference `prefs.ruleLine`, default on, so nobody's chart changes on
  update. Off hides the line and the "level is" sentence under the chart.
  Consider defaulting it off for futures, indices and crypto symbols, where
  an all-time-high rule is not the owner's stock rule; that exception needs
  the owner's agreement, as preferences must not reset choices.
- Give the rule line the same autoscale guard as the break-even line: it
  joins the price scale only when it is near the candles.
- Events stay, but each button shows what it found, for example
  "Earnings (4)" or "Filings (none for HG=F)", and the note under the chart
  says plainly when a kind has nothing for this symbol and period. A switch
  that visibly does nothing should not exist.
- Fix or remove the dead selectors in `static/phone.js`, and add a mobile
  test that fails when the fold, the indicators button or the rule switch is
  missing at phone width.

## Proposal B, minimal: hide the line, drop the events fold

- Add only the rule line on/off switch (same preference and autoscale guard
  as above) to Chart view and Customize.
- Remove the events buttons from the phone fold and keep events only in
  Customize, as 2.19.0 already decided for the chart page. The space goes to
  a direct "Indicators" button under the chart.
- Smaller diff, but events remain undiscoverable and unexplained, and the
  dead `phone.js` block still needs the same fix.

## Acceptance checks, either proposal

- `HG=F` on 6M at phone width: candles fill the chart with the rule line
  off; switching it on does not squash them.
- A held US share: Bollinger Bands and one SMA can be added and removed from
  the phone fold, survive a reload, and match the computer.
- Events on a held US share show markers and a count; on `HG=F` each kind
  says why it is empty.
- Preferences from the previous version survive; `VERSION` unchanged until
  the owner approves a release.
