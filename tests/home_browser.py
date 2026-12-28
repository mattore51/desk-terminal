"""Offline Home regression checks. Run with Python Playwright and Chromium.

No running Desk server or personal data needed. Playwright serves the real
static files and intercepts every API call, including preference writes.
"""
from datetime import datetime
from pathlib import Path
import shutil
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright


STATIC = Path(__file__).resolve().parents[1] / "static"
NY = ZoneInfo("America/New_York")


def stamp(date, hour):
    return datetime.fromisoformat(f"{date}T{hour}").replace(tzinfo=NY).timestamp()


def session(day, short=False):
    return dict(date=day, pre=stamp(day, "04:00"), open=stamp(day, "09:30"),
                close=stamp(day, "13:00" if short else "16:00"),
                post=stamp(day, "17:00" if short else "20:00"), short=short)


def check(browser):
    prefs, errors = {}, []
    sessions = [session("2027-03-12"), session("2027-03-15"), session("2027-03-16"),
                session("2027-11-24"), session("2027-11-26", True), session("2027-11-29")]
    data = {
        "nyse": dict(sessions=sessions, sources={"2027": "calculated"}, days={}),
        "board": dict(markets=[dict(title="US index ETFs", rows=[dict(symbol="SPY", label="S&P 500")])],
                      portfolio=[], watchlist=[dict(symbol="SPY", label="S&P 500")], own=[]),
        "board-quotes": {"SPY": dict(symbol="SPY", price=100, pct=1)},
        "portfolio": dict(rows=[dict(symbol="TEST", value=800, day=20, cost=750)]),
        "movers": [dict(title=name, rows=[dict(symbol="MSFT", pct=2, price=15, name="Microsoft", volume=1200000)])
                   for name in ("Gainers", "Losers", "Most active")],
        "news": {"items": []},
        "dividends/MSFT": {"payments": []},
        "quote/MSFT": {"symbol": "MSFT", "price": 100},
        "quote/NVDA": {"symbol": "NVDA", "price": 120},
        "news/MSFT": {"items": []}, "news/NVDA": {"items": []},
        "search": [dict(symbol="MSFT", name="Microsoft", exchange="Nasdaq")],
    }

    def intercept(route):
        path = urlsplit(route.request.url).path
        if not path.startswith("/api/"):
            return route.fulfill(path=STATIC / (path.lstrip("/") or "index.html"))
        key = path[5:]
        if key == "ui":
            if route.request.method == "POST":
                prefs.update(route.request.post_data_json)
            return route.fulfill(json=dict(prefs=prefs, sources=[], topics=[], groups={}))
        if key == "stream":
            return route.fulfill(body="")
        if key == "movers" and not data[key]:
            return route.fulfill(status=502, json={})
        return route.fulfill(json=data.get(key, {}))

    page = browser.new_page(reduced_motion="reduce", has_touch=True, viewport={"width": 390, "height": 844})
    page.set_default_timeout(5000)
    page.route("**/*", intercept)
    page.on("pageerror", lambda error: errors.append(error.stack))
    page.clock.set_fixed_time(datetime(2027, 3, 15, 11, 0, tzinfo=NY))
    page.goto("http://desk.test/")
    page.wait_for_selector("#home .funds")
    assert "€800" in page.inner_text("#home-balance")
    assert "Regular" in page.inner_text("#home-sessions")
    assert page.is_visible("#home-headlines")
    assert page.evaluate("homeCards().slice(0,4)") == ["balance", "sessions", "moves", "funds"]
    page.wait_for_selector("#home-moves .mover")
    for width, height in [(320, 640), (375, 667), (844, 390), (390, 844)]:
        page.set_viewport_size(dict(width=width, height=height))
        page.wait_for_function("small.matches && view.clientWidth === innerWidth")
        assert page.evaluate("view.scrollWidth === view.clientWidth")
        assert page.evaluate("document.querySelector('.mover').getBoundingClientRect().bottom <= view.getBoundingClientRect().bottom")
        page.tap("#active")
        assert page.evaluate("directory.scrollWidth === directory.clientWidth")
        assert page.evaluate("Array.from(directory.querySelectorAll('button')).every(b => b.offsetHeight >= 44 && b.offsetWidth >= 44)")
        if height > width:
            assert page.evaluate("directory.scrollHeight === directory.clientHeight")
        page.tap("[data-dismiss]")
    page.tap('[data-movers="2"]')
    assert "Vol 1.20M" in page.inner_text(".picked .movePrice")
    page.tap(".picked .stockMenu")
    assert "Microsoft" in page.inner_text("#dirTitle")
    page.keyboard.press("Escape")
    assert page.evaluate("[state.fn, state.symbol]") == ["HOME", "NVDA"]
    page.tap(".picked .stockMenu")
    page.tap('#directory [data-fn="CN"]')
    assert page.evaluate("[selection(),state.symbol,state.fn]") == ["NVDA", "MSFT", "CN"]
    assert page.evaluate("store.get('state', {symbol:'NVDA'}).symbol") == "NVDA"
    page.tap('[data-tab="HOME"]')
    assert page.evaluate("[state.symbol,state.fn]") == ["NVDA", "HOME"]
    page.click('[data-movers="1"]')
    assert page.is_visible(".moveGroups > div:nth-child(2)")
    page.click("#eye")
    page.wait_for_selector("#home-balance button")
    assert "800" not in page.inner_text("#home-balance")
    assert "*****" in page.inner_text("#home-balance")

    for day, hour, phase in [
        ("2027-03-12", "20:00", "Closed"), ("2027-03-14", "20:59", "Closed"),
        ("2027-03-14", "21:00", "Overnight"), ("2027-03-15", "04:00", "Pre-market"),
        ("2027-03-15", "09:30", "Regular"), ("2027-03-15", "16:00", "After hours"),
        ("2027-03-15", "20:00", "Daily pause"), ("2027-03-15", "21:00", "Overnight"),
        ("2027-11-24", "21:00", "Closed"), ("2027-11-25", "21:00", "Overnight"),
        ("2027-11-26", "13:00", "After hours"), ("2027-11-26", "17:00", "Closed"),
    ]:
        actual = page.evaluate("now => tradingPhase(nyse.sessions, now).phase", stamp(day, hour))
        assert actual == phase, (day, hour, actual)
    assert page.evaluate("tradingPhase([], Date.now()/1000)") is None

    page.click('#home [data-set-tab="home"]')
    page.wait_for_selector('[data-list="phone"]')
    assert page.evaluate("document.querySelector('#setbody [data-list]').dataset.list") == "phone"
    page.click('[data-list="phone"] [data-key="sessions"] [data-mv="-1"]')
    page.click('[data-list="phone"] [data-key="funds"] [data-hide]')
    page.select_option('[data-pref="home"]', "HELP")
    page.evaluate("saving")
    assert prefs["phoneCards"][0] == "sessions" and "funds" in prefs["phoneOff"]
    page.reload()
    page.wait_for_selector("#home-sessions")
    assert page.evaluate("document.querySelector('#home section').id") == "home-sessions"
    assert not page.query_selector("#home-funds")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.wait_for_selector("#home-funds")
    assert not page.query_selector("#home-headlines")
    page.reload()
    page.wait_for_selector('#functions [data-fn="HELP"][aria-current]')
    prefs["phoneHome"] = "board"  # edit from another open window
    page.click('#eye')
    page.evaluate("saving")
    assert prefs["phoneHome"] == "board"

    page.click("#active")
    page.fill("#lookup input", "Microsoft")
    page.click("#lookup button")
    page.click('#matches [data-inspect="MSFT"]')
    assert page.evaluate("[selection(),state.symbol,state.fn]") == ["NVDA", "MSFT", "DES"]
    page.click('#functions [data-group="Stock"]')
    page.click('#directory [data-fn="CN"]')
    assert page.evaluate("[selection(),state.symbol,state.fn]") == ["NVDA", "MSFT", "CN"]
    page.click("#previewStock button")
    assert page.evaluate("[state.symbol,state.fn]") == ["NVDA", "CN"]

    prefs.clear()
    prefs.update(home="HELP", phonePrices=True, menu=["HELP"], menuOff=["INS"], tabs=["NEWS","PORT","PIE"])
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload()
    page.wait_for_selector("body[data-pane=board]")
    page.evaluate("saving")
    assert prefs["tabs"][0] == "NEWS" and not prefs["groupMenu"]
    prefs.pop("phoneHome")
    prefs["phonePrices"] = False
    page.reload()
    page.wait_for_selector("body[data-pane=''] #view h1")
    assert page.evaluate("state.fn") == "HELP"
    page.evaluate("saving")
    prefs.update(phoneHome="HOME", colours="amber")
    data["movers"] = []
    page.reload()
    page.wait_for_selector("#home-moves .dim")
    assert "unavailable" in page.inner_text("#home-moves")
    assert "€800" in page.inner_text("#home-balance")
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        check(browser)
        browser.close()
        print("Home browser checks passed")
