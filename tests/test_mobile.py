"""Offline screen checks. Optional dependencies: Python Playwright and Chromium."""
import os
import shutil
import unittest
from pathlib import Path
from urllib.parse import urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

CHROMIUM = os.environ.get("DESK_TEST_CHROMIUM") or shutil.which("chromium")
STATIC = Path(__file__).resolve().parents[1] / "static"


@unittest.skipUnless(sync_playwright and CHROMIUM, "needs Playwright and Chromium")
class Mobile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = sync_playwright().start()
        cls.addClassCleanup(cls.runner.stop)
        cls.browser = cls.runner.chromium.launch(executable_path=CHROMIUM)
        cls.addClassCleanup(cls.browser.close)

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if urlsplit(route.request.url).hostname != "desk.test":
            self.outside.append(route.request.url)
            return route.fulfill(body="<p>outside", content_type="text/html")
        if path.startswith("/api/"):
            self.requests.append(path)
            body = {
                "/api/ui": dict(prefs=self.prefs, sources=[], groups={}, topics=["Markets"]),
                "/api/board": dict(markets=[], watchlist=[], portfolio=[], own=[]),
                "/api/topic/Markets": dict(items=[dict(symbols=[f"COMPANY{i}.TEST" for i in range(6)],
                                                       title="Synthetic headline", source="Test", time=1800000000,
                                                       url="https://example.test/news")]),
                "/api/nyse": dict(sessions=[]),
                "/api/portfolio": dict(rows=[], example=None),
                "/api/trades": dict(rows=[], realised=0, backup=None),
                "/api/dividends": dict(rows=[]),
                "/api/examples": [],
                "/api/tradingview/NVDA": dict(symbol="NASDAQ:NVDA", note="Delayed."),
                "/api/tradingview/VOD.L": dict(symbol=None, note="Not carried."),
                "/api/drawings/NVDA": dict(shapes=[]), "/api/drawings/VOD.L": dict(shapes=[]),
                **{f"/api/quote/{s}": dict(symbol=s, name=s, price=10, pct=1, change=0.1, currency="USD") for s in ("NVDA", "VOD.L")},
                **{f"/api/chart/{s}": dict(bars=[[f"2026-01-0{d}", 9, 11, 8, 10, 100] for d in range(1, 8)], intraday=False,
                                           ath=11, ath_date="2026-01-07") for s in ("NVDA", "VOD.L")},
            }.get(path, {})
            route.fulfill(json=body)
        else:
            route.fulfill(path=STATIC / (path.lstrip("/") or "index.html"))

    def open_page(self, android=True, width=390, bridge="{}", **settings):
        self.prefs = dict(newsPlan=1, home="SQL", quoteLayout=1, goldPlan=1, phonePrices=False, **settings)
        self.requests, self.outside = [], []
        page = self.browser.new_page(viewport={"width": width, "height": 720}, is_mobile=True,
                                     has_touch=True, reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4000)
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        if android:
            page.add_init_script("window.DeskAndroid = " + bridge)
        page.goto("http://desk.test/")
        page.wait_for_function("board && view.dataset.page === 'SQL'")
        return page

    def setUp(self):
        self.errors = []

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_native_sync_has_no_web_credentials(self):
        for android in (True, False):
            page = self.open_page(android=android, bridge="{portfolioSync(){window.reviewed = true}}")
            page.evaluate("go('PORT')")
            page.wait_for_selector("#exportmsg", state="attached")
            button = page.locator("[data-github-sync]")
            self.assertEqual(button.count(), int(android))
            if android:
                button.tap()
                self.assertTrue(page.evaluate("window.reviewed"))
                self.assertEqual(page.locator("input[type=password]").count(), 0)
                self.assertFalse(any("github" in url for url in self.outside + self.requests))

    def test_quotes_arriving_under_menu(self):
        page = self.open_page(boardPeriod="1W")
        page.locator('#tabs [data-tab=menu]').tap()
        page.evaluate("""() => {
          board.watchlist = Array.from({length: 12}, (_, i) =>
            ({symbol: 'S' + i, label: 'Stock ' + i, price: 10, pct: 2}));
          paintBoard(); paintTape(); getTrends();
        }""")
        self.assertEqual(page.locator("#tape [data-go], #board .q").count(), 0)
        page.locator('#functions [data-fn=HELP]').tap()
        self.assertEqual(page.locator("#tape [data-go]").count(), 24)
        self.assertEqual(page.locator("#board .q, #helpTopics .helpLink").count(), 0)
        self.assertNotIn("/api/trends", self.requests)
        self.assertNotIn("/api/portfolio", self.requests)
        page.locator('#tabs [data-tab=menu]').tap()
        page.locator('[aria-controls="functions-MOV"]').tap()
        with page.expect_request("**/api/trends?*"):
            page.locator('#functions [data-tab=board]').tap()
        self.assertEqual(page.locator("#board .q").count(), 12)
        page.evaluate("prefs.tape = false; paintMenu(); paintTape()")
        self.assertEqual(page.locator("#tape button").count(), 0)

    def test_menu_and_help_cover_every_page(self):
        for android in (True, False):
            with self.subTest(android=android):
                page = self.open_page(android, width=320)
                page.locator('#tabs [data-tab=menu]').tap()
                for root in ("functions", "helpTopics"):
                    box = page.locator("#" + root)
                    self.assertTrue(box.is_visible())
                    self.assertTrue(box.evaluate("e => e.scrollWidth <= e.clientWidth"))
                    keys = []
                    for topic in box.locator(".topic").all():
                        topic.tap()
                        self.assertEqual(box.locator("section>div:not([hidden])").count(), 1)
                        keys += box.locator("section>div button").evaluate_all("""buttons => buttons.map(
                          b => b.dataset.fn || b.dataset.pick || b.dataset.tab || b.dataset.go.split(' ').pop())""")
                    if root == "functions":
                        self.assertCountEqual(keys, page.evaluate("PAGES.filter(k => k !== 'HELP')") +
                                              (["board"] if android else []))
                        box.locator('[data-fn=HELP]').tap()
                    else:
                        self.assertCountEqual(keys, page.evaluate("PAGES.filter(k => k !== 'HELP')") + ["SET"])
                        box.locator('[data-go=SET]').tap()
                        page.wait_for_selector('#view[data-page=SET]')

    def test_long_shortcuts_and_back_from_help(self):
        page = self.open_page(width=320, appTabs=['IV', 'SINC', 'IMPH', 'HOUR'])
        self.assertTrue(page.locator('#tabs button').evaluate_all(
            'buttons => buttons.every(b => b.scrollWidth <= b.clientWidth)'))
        page.locator('#tabs [data-tab=menu]').tap()
        page.locator('#functions [data-fn=HELP]').tap()
        self.assertTrue(page.evaluate("phoneBack()"))
        page.wait_for_selector('#view[data-page=SQL]')

    def test_landscape_preferences_and_company_picker(self):
        page = self.open_page(width=900, menu=["FA", "GP"], menuOff=["HELP", "IV"])
        page.set_viewport_size({"width": 900, "height": 390})
        page.locator('#tabs [data-tab=menu]').tap()
        page.locator('[aria-controls="functions-DES"]').tap()
        self.assertEqual(page.locator('#functions [data-fn=HELP], #functions [data-pick=IV]').count(), 0)
        self.assertEqual(page.locator('#functions [data-pick]').first.get_attribute("data-pick"), 'FA')
        page.locator('#functions [data-pick=GP]').tap()
        page.wait_for_selector('#pickq')

    def test_android_updates_only_on_stable_build(self):
        page = self.open_page(bridge="""{stableBuild: () => 16, actions: [],
            checkUpdates(x) { this.actions.push(x) }, exportUpdateBackup() { this.actions.push('backup') }}""")
        page.evaluate("go('SET')")
        page.locator('[data-check-android]').tap()
        page.locator('[data-backup-android]').tap()
        page.evaluate("checkVersion()")
        self.assertEqual(page.evaluate("DeskAndroid.actions.slice(-3)"), [True, "backup", False])
        self.assertEqual(page.locator('[data-update]').count(), 0)
        desktop = self.open_page(android=False, width=1280)
        desktop.evaluate("go('SET')")
        desktop.wait_for_selector('#welcomeForm')
        self.assertEqual(desktop.locator('[data-check-android], [data-backup-android]').count(), 0)

    def test_news_wraps_tickers(self):
        page = self.open_page(width=320)
        page.evaluate("go('NEWS')")
        story = page.locator("#view .story").first
        story.wait_for()
        self.assertEqual(story.locator("i").count(), 6)
        for width in (320, 360, 390, 720):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 720})
                self.assertTrue(story.evaluate("""el => [document.documentElement, view, el].every(
                    node => node.scrollWidth <= node.clientWidth) &&
                    [...el.querySelectorAll('i')].every(i => i.getBoundingClientRect().right <= innerWidth)"""))

    def check_desk_chart(self, page):
        page.wait_for_selector("#chart canvas")
        page.wait_for_function("active && chart.timeScale().getVisibleLogicalRange() !== null")
        self.assertTrue(page.evaluate("chart.timeScale().width() > 0"))
        self.assertEqual(page.evaluate("""() => {
            active.tick({time: Date.parse('2026-01-08T15:00:00Z') / 1000, session: 'regular', price: 12});
            const bars = chart.panes()[0].getSeries()[0].data();
            return [bars.length, bars.at(-1).close];
        }"""), [8, 12])

    def test_tradingview_never_shares_the_page_with_the_app(self):
        page = self.open_page(chartSource="tradingview", insight=False,
                              bridge="{opened: [], tradingview(...asked) { this.opened.push(asked) }}")
        page.evaluate("go('GP', 'NVDA')")
        page.wait_for_selector("[data-source=desk][aria-pressed=true]")
        page.locator("[data-source=tradingview]").tap()
        page.wait_for_function("DeskAndroid.opened.length === 1")
        self.assertEqual(page.evaluate("DeskAndroid.opened[0][0]"), "NASDAQ:NVDA")
        self.check_desk_chart(page)
        page.evaluate("go('GP', 'VOD.L')")
        page.wait_for_function("state.symbol === 'VOD.L' && view.textContent.includes('VOD.L')")
        page.locator("[data-source=tradingview]").tap()
        page.wait_for_function("document.querySelector('#tvnote')?.textContent === 'Not carried.'")
        self.assertEqual(page.evaluate("DeskAndroid.opened.length"), 1)
        self.assertEqual(page.locator("iframe, [data-view=chartSource]").count(), 0)
        self.assertEqual(page.evaluate("prefs.chartSource"), "tradingview")  # the choice of the computer is kept
        self.assertEqual(self.outside, [])

    def test_tradingview_stays_in_the_page_on_the_computer(self):
        page = self.open_page(android=False, width=1200, chartSource="tradingview", insight=False)
        page.evaluate("go('GP', 'NVDA')")
        page.wait_for_selector("#tv iframe")
        self.assertTrue(page.locator("#tv iframe").get_attribute("src").startswith(
            "https://s.tradingview.com/widgetembed/?symbol=NASDAQ%3ANVDA"))
        page.locator("[data-source=desk]").tap()
        page.wait_for_function("!document.querySelector('iframe')")
        self.check_desk_chart(page)
        self.assertEqual(page.evaluate("prefs.chartSource"), "desk")
