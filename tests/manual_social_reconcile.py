"""Optional Chromium smoke for the reconciled SOC page.

Run with the app libraries and Playwright installed:
    python tests/manual_social_reconcile.py --chromium /usr/bin/chromium

Uses the actual app server and real UI/routes, synthetic providers, unrelated
background market responses stubbed, disposable data. No external requests.
"""
import argparse
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def serve_fixture():
    data = Path(os.environ["DESK_DATA"]).resolve()
    if data.name != "data" or not data.parent.name.startswith("desk-social-smoke-") or not (data.parent / ".fixture").is_file():
        raise RuntimeError("The fixture server requires a disposable smoke directory.")
    import server
    from desk.social_radar import Radar, normalize_tradestie

    radar = Radar(fetch=lambda day: normalize_tradestie([
        {"ticker": "TEST", "no_of_comments": 42, "sentiment": "Bullish",
         "sentiment_score": .25},
        {"ticker": "DEMO", "no_of_comments": 17, "sentiment": "Bearish",
         "sentiment_score": -.30},
    ]))

    def bluesky_fixture(stop):
        with radar.lock:
            now = radar.clock()
            radar.blue.begin(now - 30)
            radar.blue.ingest({"collection": "app.bsky.feed.post", "did": "fixture",
                "rkey": "sample", "operation": "create", "seq": 1,
                "record": {"text": "$TEST bullish", "createdAt": datetime.fromtimestamp(now - 1, timezone.utc).isoformat()}}, now)
            radar.info["bluesky"].update(status="connected", last_success=now)
        # No public socket is opened. Stop uses the normal lifecycle.
        stop.wait()

    radar._bluesky = bluesky_fixture
    server.RADAR = radar
    server.hub.start = lambda: None
    server.watch_alerts = lambda: None
    server.keep_volatility = lambda: None
    server.dividend_report = lambda *a, **k: {
        "rows": [], "payments": [], "failed": [{"symbol": "TEST", "name": "Fixture"}],
        "undated": [{"symbol": "DEMO", "name": "Undated fixture"}],
        "unlisted": [{"symbol": "NONE", "name": "No history fixture"}],
        "tax": 0, "received": 0, "pending": 0, "yearly": 0,
    }
    server.serve()


def smoke(chromium, tmp):
    import httpx
    from playwright.sync_api import sync_playwright, expect
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    (Path(tmp) / ".fixture").touch()
    env = dict(os.environ, HOME=tmp, DESK_DATA=str(Path(tmp) / "data"),
               DESK_PORT=str(port), DESK_NO_BROWSER="1")
    proc = subprocess.Popen([sys.executable, __file__, "--serve-fixture"], cwd=ROOT, env=env)
    try:
        with httpx.Client(base_url=url, headers={"X-Desk": "1"}, trust_env=False) as client:
            for _ in range(120):
                try:
                    if client.get("/api/social/overview", timeout=.5).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                if proc.poll() is not None:
                    raise RuntimeError("Fixture server exited")
                time.sleep(.25)
            else:
                raise RuntimeError("Fixture server did not start")

            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium)
                for width, height in ((1440, 920), (390, 844)):
                    for theme in ("blue", "amber"):
                        client.post("/api/ui", json={"home": "SOC", "phonePrices": False,
                             "colours": theme, "menu": ["PORT", "DIV", "IMPH"],
                             "menuOff": [], "tape": False, "news": False,
                             "board": False}).raise_for_status()
                        context = browser.new_context(viewport={"width": width, "height": height},
                                                      reduced_motion="reduce")
                        page = context.new_page()
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))

                        def intercept(route):
                            u = urlparse(route.request.url)
                            if u.netloc != f"127.0.0.1:{port}":
                                route.abort()
                                return
                            if not u.path.startswith("/api/") or u.path.startswith("/api/social/") or u.path in ("/api/ui", "/api/dividends"):
                                route.continue_()
                                return
                            fixtures = {
                                "/api/board": {"markets": [], "watchlist": [], "portfolio": [],
                                               "own": [], "codes": {}, "example": None},
                                "/api/portfolio": {"rows": []},
                                "/api/news": {"items": []},
                                "/api/nyse": {"sessions": [], "days": {}, "sources": {}},
                            }
                            if u.path == "/api/stream":
                                route.fulfill(status=200, body=json.dumps({"now": time.time(),
                                     "push": 0, "ticks": []}) + "\n",
                                     content_type="application/x-ndjson")
                            else:
                                route.fulfill(status=200, json=fixtures.get(u.path, {}))

                        page.route("**/*", intercept)
                        page.goto(url)
                        expect(page.get_by_role("heading", name="Social Radar PILOT")).to_be_visible()
                        expect(page.locator("#gear")).to_be_visible()
                        expect(page.locator('[data-social-toggle="tradestie"]')).to_have_text("Start source")
                        expect(page.locator('[data-social-toggle="bluesky"]')).to_have_text("Start source")
                        page.locator('[data-social-toggle="tradestie"]').click()
                        for _ in range(40):
                            if client.get("/api/social/overview").json()["tradestie"]["status"] == "ready":
                                break
                            time.sleep(.05)
                        if not page.locator('[data-social-detail="TEST"]').count():
                            page.locator('[data-social-sort="mentions"]').click()
                        ticker = page.locator('[data-social-detail="TEST"]')
                        expect(ticker).to_be_visible()
                        expect(ticker).to_have_css("text-decoration-line", "underline")
                        expect(ticker).to_have_css("color", "rgb(255, 201, 60)" if theme == "blue" else "rgb(124, 196, 255)")
                        assert page.locator("html").evaluate("e => e.classList.contains('amber')") == (theme == "amber")
                        expect(page.locator(".soc-table")).to_contain_text("Bullish")
                        page.locator('[data-social-sort="bearish"]').click()
                        expect(page.locator(".soc-table tbody tr").first).to_contain_text("DEMO")
                        ticker.click()
                        expect(page.locator(".soc-detail")).to_contain_text("not a share")
                        assert page.locator("#view").evaluate("e => e.scrollWidth <= e.clientWidth + 2"), (width, theme)
                        page.locator('[data-social-toggle="bluesky"]').click()
                        page.locator('[data-social-source="bluesky"]').click()
                        expect(page.locator("#view")).to_contain_text("Partial window")
                        expect(page.locator("#view")).to_contain_text("Growth needs two complete windows")
                        expect(page.locator("[data-social-detail=TEST]")).to_be_visible()
                        expect(page.locator(".soc-table")).to_contain_text("limited sample")
                        page.locator('[data-social-window="900"]').click()
                        expect(page.locator('[data-social-window="900"]')).to_have_attribute("aria-pressed", "true")
                        page.locator('[data-social-toggle="bluesky"]').click()
                        expect(page.locator('[data-social-toggle="bluesky"]')).to_have_text("Start source")
                        page.locator('[data-social-toggle="tradestie"]').click()
                        expect(page.locator('[data-social-toggle="tradestie"]')).to_have_text("Start source")
                        assert not client.get("/api/social/overview").json()["tradestie"]["enabled"]
                        assert not client.get("/api/social/overview").json()["bluesky"]["enabled"]

                        def command(code, heading):
                            page.locator("#cmd").fill(code)
                            page.locator("#cmd").press("Enter")
                            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()

                        command("HELP", "How to use it")
                        expect(page.locator('#view [data-go="SOC"]')).to_be_visible()
                        expect(page.locator('#view [data-go="IMPH"]')).to_be_visible()
                        command("IMPH", "Import help")
                        expect(page.locator("#aiprompt")).to_be_visible()
                        expect(page.locator("[data-copyprompt]")).to_be_visible()
                        command("DIV", "Dividends")
                        expect(page.locator(".dnotes summary")).to_contain_text("2 to check")
                        assert not page.locator(".dnotes").evaluate("e => e.open")
                        page.locator(".dnotes summary").click()
                        expect(page.locator(".dnotes")).to_contain_text("No dividend history")
                        prefs = client.get("/api/ui").json()["prefs"]
                        assert prefs["menu"] == ["PORT", "DIV", "IMPH"] and prefs["colours"] == theme
                        assert not errors, errors
                        page.goto("about:blank")
                        page.unroute_all(behavior="wait")
                        context.close()
                        print(f"PASS: {width}x{height} {theme}, SOC/HELP/IMPH/DIV, theme/prefs/security fixture", flush=True)
                browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium")
    parser.add_argument("--serve-fixture", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.serve_fixture:
        serve_fixture()
    else:
        with tempfile.TemporaryDirectory(prefix="desk-social-smoke-") as tmp:
            smoke(args.chromium, tmp)
