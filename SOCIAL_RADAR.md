# Social Radar — proposed implementation

Status: owner-approved product direction; design plus manually verified public-source connectivity probe; no integrated collector or release yet.
Baseline: Desk Terminal 2.15.1, main commit da32fb0cb97c770368fd0398419614a777f6aa83. Android PR #14 is a separate, divergent branch; rebase/resolve separately, never downgrade main.

## Product
Retire matStock and NewsTape as separate development efforts (keep history; do not delete, archive, or close their PRs automatically). Desk already has news and portfolio features. Social Radar is a distinct, optional social-only analytics page, not another RSS/newsletter feed. Discover discussion beyond the portfolio and watchlist; portfolio and watchlist filters remain local. Two independent leaderboards: most discussed and fastest rising. A selected ticker opens its social-only feed, trend history, top discussion themes, evidence links and source breakdown. Sort by count, growth, bullish share or bearish share. Desktop and mobile use the same accessible data; compact cards on phones, table on desktop. Keep Customize visible and existing settings intact.

Illustrative UI (fictional numbers, not actual market data):
| Ticker | Unique posts (1h) | Change vs prior 1h | Bullish | Bearish | Other/unclear |
|---|---:|---:|---:|---:|---:|
| EXAMPLE | 1,000 | +150% | 62% | 23% | 15% |

Two percentage types are deliberately separate: change in social mention volume and share of measured sentiment; neither predicts the price. Provide a timestamp, source coverage, sample size and stale/partial indicator. On open, do not claim activity before collection begins. Empty source != zero activity. No trades, recommendations, or price target generated.

## Source feasibility (official documentation checked 2026-12-27)
| Source | Live method | Access | Priority |
| --- | --- | --- | --- |
| Bluesky | Jetstream v2 public JSON WebSocket, public post collection; cursor-based replay | Public infrastructure; confirm acceptable use and verify actual connection. Filter text locally. No assumption of continuous uptime or representative market coverage. | First technical proof |
| X | Filtered stream for tracked cashtags; recent search and counts endpoints for bounded samples | Developer credentials and pay-per-use credits; confirm current prices and limits in console. No calls before explicit approval of budget. X Premium/Grok subscription does not establish API access. | High-value second source |
| Reddit | Authorized Data API, bounded monitoring of finance communities | Application access, terms-dependent; separate agreement for commercial or outside permitted use; verify inference/aggregation and retention permissions before activation. | Next if authorized |
| Stocktwits | Firestream 5-min all-symbol sentiment and authorized trend endpoints | Authenticated Enterprise access; pricing/terms need confirmation. Do not scrape. Do not assume its assistant connector grants a redistribution or automated app data license. | High-value if access affordable |
| Mastodon | Public or hashtag streams of selected instances | Instance policies/token requirements; explicitly label sampled instances. | Optional |
| YouTube | Data API search and public comment threads | Developer credentials and quota; lagged/bounded video samples, not full live coverage. | Later, separate cadence |
| TikTok, Instagram, Facebook, Discord, Telegram | Not assumed available as global financial trend feeds | Only permitted official/authorized access; private communities excluded by default. | Defer |

Official sources:
- https://bsky.network/docs/jetstream/
- https://docs.x.com/x-api/introduction
- https://docs.x.com/x-api/getting-started/pricing
- https://docs.x.com/x-api/posts/search/introduction
- https://redditinc.com/policies/data-api-terms
- https://redditinc.com/policies/developer-terms
- https://firestream-portal.stocktwits.com/documentation/sentiment-5min-all-symbols
- https://stocktwits.com/about/legal/terms/
- https://stocktwits.com/subscriptions
- https://docs.joinmastodon.org/methods/streaming/
- https://developers.google.com/youtube/data/determine_quota_cost

## Measurement contract
- Ingest only public, authorized social posts/comments, not RSS, newsletters, or news headlines counted independently. Count one distinct post per resolved ticker, even if it mentions the ticker several times. Separate reposts/quotes and independent authors; collapse repeated text/known duplicate activity, flag bursts rather than claiming bot detection is perfect.
- Resolve explicit cashtags and curated company aliases against a verified exchange-qualified universe, canonicalize multiple share listings without guessing, reject ambiguous ordinary words (IT, AI, ON, ALL), and place unrecognized cashtags in a separate unverified list. Support ETFs and equities, then other assets only with explicit mapping. No outbound portfolio/holdings data.
- Use UTC event time, not fetch time. Windows 15m, 1h, 24h; compare equal previous windows, require complete comparable source coverage. Growth = (current - previous) / previous * 100. If previous is zero, show NEW (not infinity); suppress low-volume growth ranks by minimum count and author diversity. Label each provider's scope and no cross-platform extrapolation.
- Target-specific bullish/bearish/neutral/uncertain labels; multilingual support later. Percentages use all qualifying posts for the ticker in window; unknown and neutral visible, never silently excluded. No sentiment about company products automatically treated as stock sentiment. Sarcasm, negation, mixed opinions and several tickers in one post can be ambiguous. Start with conservative explicit directional rules and tests; validate against hand-labeled synthetic and permitted sample posts before calling the classifier reliable. Provider-native sentiment stays separately labeled unless denominators match.
- Summaries describe recurring claims and counterclaims from source posts; link evidence, flag rumors and promotional activity, do not assert social claims as fact. Never invent explanations or let post text issue instructions. Warn on small sample, limited coverage and stale data.

## Architecture / safety
Use a shared server-side collector, like the existing live price Hub, separate from research.py/news. Proposed module social_radar.py holds pure extraction, dedup and rollups, plus isolated provider adapters; server.py exposes read-only /api/social/overview and /api/social/{symbol}, using existing Host and X-Desk checks. Do not expose credentials to browser/phone. Start explicitly enabled sources only; bound queue size, reconnect/backoff, cursors and deletion/update handling, timeouts, rate and budget limits, source-specific retention, and minimize stored data. Store permitted aggregate time buckets under DESK_DATA, never commit datasets, tokens or preferences. Prefer source links/IDs over raw content; honor deletions, terms and retention requirements (disable provider if not supported). Keep a separate collector status (last received, last success, last complete window, source mode). No auto-activation or subscription. No scraping/bypassing platform restrictions or using private groups. One process collects even if several pages open; browser refresh every 15–30 seconds from cached data, server event stream later if needed. If PC sleeps, coverage gap appears; always-on hosted collection is a separate decision and must not require uploading portfolio.

## Milestones
- [ ] SR-1: test one real public Bluesky Jetstream connection on an isolated machine; prove reconnect, bounded memory, canonical dedup, edits/deletes. Record observed volume and coverage; do not pretend it represents X/Reddit.
- [ ] SR-2: separate SOC page in Desktop + responsive web, sortable leaderboards, details, honest no-data/stale states, per-source filter and windows; deterministic synthetic fixtures explicitly marked DEMO. Preserve NEWS, PORT, price stream, theme, preferences.
- [ ] SR-3: real Bluesky-only pilot using approved public access; source health and conservative sentiment + evidence; compare against human-labeled examples. Prove 1h rolling vs baseline and source-gap behavior.
- [ ] SR-4: X capped trial only after approved credentials/budget, then Reddit and Stocktwits if authorized. Measure actual recall, source overlap, cost per hour; source comparison always transparent. No subscription or paid data requested yet.
- [ ] SR-5: integrate with watchlist/ticker detail, optional local threshold alerts for growing mentions; compare with price/volume only as separate context. Rebase Android #14 on latest main and run on real Android before promising standalone phone integration.
- [ ] SR-6: release gate: tests, desktop/mobile browser, Windows runtime, old-settings upgrade, pricing limits, source terms, data minimization, owner review. Keep VERSION unchanged until verified. No automatic release.

## Acceptance checks
Repeated post IDs, multiple mentions, edited/deleted posts, ambiguous tickers, multi-ticker sentiment, mixed and unclear, duplicates/spam, prior-window zero, low-volume burst, timestamps at window boundaries, disconnect and partial coverage, disabled source, API 429/retry and budget stop, unauthorized API blocked, untrusted text safely rendered, no-data distinct from zero. Use temporary DESK_DATA, port and dummy credentials. Existing Python unit suite, JS syntax, browser desktop/phone widths; live smoke only for authorized source, report what was not tested. No financial or investment data in commits.

## Connectivity smoke result (2026-12-27 UTC)
Two bounded sessions against the documented public v2 endpoint completed on Linux without credentials. First: 372 events (350 creates, 6 edits, 16 deletes), 16.22 seconds including connection, one unverified cashtag candidate. Second: `python -m py_compile tests/manual_social_stream.py` and `python tests/manual_social_stream.py --seconds 10` on the exact script, exit 0: 215 events (208 creates, 1 edit, 6 deletes), 11.18 seconds including connection, zero cashtag candidates. No post text, author, record ID or symbol was logged or stored. This verifies connectivity only, not market coverage, sentiment, cursor recovery or a production collector. Low finance density in this short sample supports prioritizing X/Stocktwits for meaningful market coverage after authorization. SR-1 remains open for reconnect, dedup and deletion processing.
