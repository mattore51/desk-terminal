"""Desk Terminal: a personal market terminal that runs only on this computer.

Data: OpenBB + Yahoo Finance (prices, profiles, news), edgartools (SEC filings),
DuckDB (local storage), public RSS feeds (headlines).
"""
import asyncio
import base64
import binascii
import hashlib
import json
import logging
import math
import os
import re
import secrets
import socket
import sys
import threading
import time
import webbrowser
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DESK_DATA", HERE / "data"))
PORT = int(os.environ.get("DESK_PORT", "8765"))
URL = f"http://127.0.0.1:{PORT}"
DATA.mkdir(parents=True, exist_ok=True)


def already_running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


if __name__ == "__main__" and already_running():
    webbrowser.open(URL)
    sys.exit(0)

print("Loading data libraries (the first start takes longer)...", flush=True)
import duckdb
import pandas as pd
import uvicorn
import yfinance as yf
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openbb import obb
from yfinance.data import YfData

import dividends
import english
import updater
import volatility
from desk import examples, importer, insight, marks, nyse, research, since, tickers, tradingview, xray
from desk.live import Hub

for name in ("yfinance", "edgar", "httpx"):
    logging.getLogger(name).setLevel(logging.CRITICAL)

# ---------------------------------------------------------------- storage

db = duckdb.connect(str(DATA / "desk.duckdb"), config={"enable_external_access": "false"})
db_lock = threading.RLock()


def sql(query, args=None):
    with db_lock:
        cur = db.execute(query, args or [])
        return cur.fetchall() if cur.description else []


@contextmanager
def atomic():
    """Everything written inside is saved together, or not at all."""
    with db_lock:  # nobody else can write into the middle of it
        db.execute("begin transaction")
        try:
            yield
            db.execute("commit")
        except BaseException:
            db.execute("rollback")
            raise


sql("""create table if not exists positions(
    platform varchar, symbol varchar, name varchar, quantity double, cost_eur double,
    manual_price_eur double, manual_date date, primary key(platform, symbol))""")
for column in ("turbo_symbol varchar", "turbo_side integer", "turbo_ratio double", "turbo_start double"):
    sql(f"alter table positions add column if not exists {column}")
sql("create table if not exists funds(symbol varchar primary key, saved double, data varchar)")
sql("create sequence if not exists alert_id")
sql("""create table if not exists alerts(id integer default nextval('alert_id'), symbol varchar, name varchar, kind varchar,
    level double, note varchar, fired double, fired_price double, seen boolean default false)""")
sql("create table if not exists watchlist(symbol varchar primary key, name varchar, pos integer)")
sql("create table if not exists settings(key varchar primary key, value varchar)")
sql("create table if not exists people(symbol varchar primary key, names varchar, saved double)")
sql("""create table if not exists prices(
    symbol varchar, date date, open double, high double, low double, close double, volume double,
    primary key(symbol, date))""")
sql("""create table if not exists insider_trades(
    accession varchar, line integer, symbol varchar, date date, insider varchar, position varchar,
    code varchar, description varchar, shares double, price double, value double, url varchar,
    primary key(accession, line))""")


def setting(key):
    rows = sql("select value from settings where key=?", [key])
    return rows[0][0] if rows else None


def put_setting(key, value):
    sql("insert or replace into settings values(?,?)", [key, value])


def shown():
    """The table on screen: the user's own positions, or the example being looked at. Only reads use it."""
    return "example_positions" if setting("example") else "positions"


sql("create sequence if not exists trade_id")
sql("""create table if not exists trades(id integer default nextval('trade_id'), platform varchar, symbol varchar, name varchar, date date, side varchar,
    quantity double, amount_eur double, cost_eur double, currency varchar, amount double)""")
for column in ("ref varchar", "account varchar", "at_time varchar"):  # tell apart two operations of the same day
    sql(f"alter table trades add column if not exists {column}")
sql("create table if not exists translations(original varchar primary key, english varchar, language varchar, saved double)")
sql("delete from translations where saved < ?", [time.time() - 40 * 86400])
sql("create table if not exists backups(saved double primary key, data varchar)")

sql("create table if not exists example_positions as select * from positions limit 0")
sql("create table if not exists isins(isin varchar primary key, symbol varchar)")
# Cash and whatever else has no market price. A table of its own, so earlier versions are not disturbed.
sql("create sequence if not exists holding_id")
sql("""create table if not exists holdings(id integer default nextval('holding_id'), platform varchar, name varchar, kind varchar,
    currency varchar, amount double, cost_eur double, updated date)""")

sql("create table if not exists holding_since(platform varchar, symbol varchar, since date, primary key(platform, symbol))")
# Implied volatility of each day, because nobody gives its past for free. Symbol is the one whose options were read.
sql("create table if not exists iv_history(symbol varchar, date date, iv30 double, primary key(symbol, date))")
sql("create sequence if not exists visit_id")
sql("create table if not exists visits(id integer default nextval('visit_id'), seen double, data varchar)")

seed_file = HERE / "seed.json"
seed = json.loads(seed_file.read_text(encoding="utf-8")) if seed_file.exists() else {"positions": [], "watchlist": [["SPY", "S&P 500 (SPY)"], ["AAPL", "Apple"], ["MSFT", "Microsoft"], ["NVDA", "NVIDIA"], ["AMZN", "Amazon"], ["GOOGL", "Alphabet"]], "revision": 0, "replace": []}
ADD = "insert or replace into positions(platform, symbol, name, quantity, cost_eur, manual_price_eur, manual_date) values(?,?,?,?,?,?,?)"
if setting("seeded") and not setting("own") and int(setting("revision") or 1) < seed["revision"]:
    # A newer list of positions came with the update: replace only the platforms it covers.
    for platform in seed["replace"]:
        sql("delete from positions where platform=?", [platform])
        for p in seed["positions"]:
            if p[0] == platform:
                sql(ADD, p)
put_setting("revision", str(max(seed["revision"], int(setting("revision") or 1))))
if not setting("seeded"):
    for p in seed["positions"]:
        sql(ADD, p)
    for i, (s, n) in enumerate(seed["watchlist"]):
        sql("insert or replace into watchlist values(?,?,?)", [s, n, i])
    put_setting("seeded", "1")

# ---------------------------------------------------------------- helpers

_cache, _locks, _guard = {}, {}, threading.Lock()
pool = ThreadPoolExecutor(10)


refresh_time = 0.0
refresh_keys = set()


def cached(key, ttl, fn, stale=True):
    """Return a cached value; on failure fall back to the last good one."""
    with _guard:
        lock = _locks.setdefault(key, threading.Lock())
    with lock:
        hit = _cache.get(key)
        with _guard:
            refresh = key in refresh_keys
            refresh_keys.discard(key)
        if hit and not refresh and time.time() - hit[0] < ttl:
            return hit[1]
        try:
            value = fn()
        except Exception:
            if hit and stale:
                return hit[1]
            raise
        _cache[key] = (time.time(), value)
        return value


def clean(v):
    """Make a value JSON-safe."""
    if v is None or v is pd.NaT:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, (datetime, date, pd.Timestamp)):
        return v.isoformat()[:19]
    return v


SYMBOL = re.compile(r"^[A-Z0-9^][A-Z0-9.\-=^]{0,19}$")


def sym(s):
    s = (s or "").strip().upper()
    if not SYMBOL.match(s):
        raise HTTPException(400, "That does not look like a valid symbol.")
    return s


def ui_settings():
    try:
        d = json.loads(setting("ui") or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


# ---------------------------------------------------------------- quotes

# US-listed shares for monitoring. Keep their price units separate from futures.
US_FUNDS = [
    ("Commodity funds", [("UNG", "US nat. gas"), ("USO", "WTI oil"), ("BNO", "Brent oil"),
                         ("GLD", "Gold"), ("SLV", "Silver"), ("CPER", "Copper"),
                         ("PPLT", "Platinum"), ("DBA", "Agriculture")]),
    ("US index ETFs", [("SPY", "S&P 500"), ("QQQ", "Nasdaq 100"), ("DIA", "Dow Jones"), ("IWM", "Russell 2000")]),
]
PRIORITY = frozenset(s for _, rows in US_FUNDS for s, _ in rows)
MARKETS = [
    *US_FUNDS,
    ("US indices", [("^GSPC", "S&P 500"), ("^NDX", "Nasdaq 100"), ("^DJI", "Dow Jones"), ("^RUT", "Russell 2000"), ("^VIX", "VIX volatility")]),
    ("Futures", [("NG=F", "US nat. gas"), ("CL=F", "WTI oil"), ("BZ=F", "Brent oil"),
                 ("GC=F", "Gold"), ("SI=F", "Silver"), ("HG=F", "Copper"), ("PL=F", "Platinum"),
                 ("ZC=F", "Corn"), ("ZW=F", "Wheat"), ("ZS=F", "Soybeans"),
                 ("ES=F", "S&P 500 fut"), ("NQ=F", "Nasdaq 100 fut")]),
    ("Europe & Asia", [("FTSEMIB.MI", "FTSE MIB"), ("^GDAXI", "DAX"), ("^STOXX50E", "Euro Stoxx 50"), ("^N225", "Nikkei 225"), ("^HSI", "Hang Seng")]),
    ("Rates & FX", [("^TNX", "US 10Y yield %"), ("^FVX", "US 5Y yield %"), ("EURUSD=X", "EUR/USD"), ("DX-Y.NYB", "Dollar index")]),
    ("Crypto", [("BTC-USD", "Bitcoin"), ("ETH-USD", "Ethereum"), ("XRP-USD", "XRP")]),
]


def fetch_quote(s):
    t = yf.Ticker(s)
    h = t.history(period="1d", interval="5m", auto_adjust=False)
    m = t.history_metadata or {}
    price, prev = m.get("regularMarketPrice"), m.get("chartPreviousClose")
    if price is None:
        raise ValueError(f"No price for {s}")
    ts = m.get("regularMarketTime")
    if isinstance(ts, (int, float)):
        ts = datetime.fromtimestamp(ts, timezone.utc)
    cur = m.get("currency")
    if cur == "GBp":  # London quotes many shares in pence
        cur, price, prev = "GBP", price / 100, prev / 100 if prev else prev
    spark = [round(float(x), 6) for x in h["Close"].dropna().tolist()] if len(h) else []
    return {
        "symbol": s, "name": m.get("shortName") or m.get("longName") or s, "price": clean(price),
        "prev": clean(prev), "change": clean(price - prev) if prev else None,
        "pct": clean((price / prev - 1) * 100) if prev else None, "currency": cur,
        "time": ts.timestamp() if ts is not None else None, "spark": spark[::max(1, len(spark) // 40)],
        "high52": clean(m.get("fiftyTwoWeekHigh")), "low52": clean(m.get("fiftyTwoWeekLow")),
        "volume": clean(m.get("regularMarketVolume")),
    }


def snapshot(s):
    # Share requests between the board and fallback polling.
    return cached(("q", s), 9 if s in PRIORITY else 25, lambda: fetch_quote(s))


hub = Hub(snapshot, PRIORITY)


def quote(s):
    """Latest snapshot, overlaid with the live tick when that is newer."""
    q = snapshot(s)
    t = hub.ticks.get(s)
    if t and t["time"] and t["time"] >= (q["time"] or 0):
        q = {**q, "price": t["price"], "change": t["change"], "pct": t["pct"], "time": t["time"], "session": t["session"], "how": t["how"]}
    return q


def quotes(symbols):
    def safe(s):
        try:
            return s, quote(s)
        except Exception:
            return s, None
    return dict(pool.map(safe, dict.fromkeys(symbols)))


def fx_to_eur(currency, book):
    if currency == "EUR":
        return 1.0
    q = book.get(f"EUR{currency}=X")
    return 1 / q["price"] if q and q["price"] else None


# ---------------------------------------------------------------- app

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def phone_allowed(request):
    """The phone comes in through Tailscale, which adds the name of the signed-in owner."""
    try:
        mine = json.loads((DATA / "phone.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (request.headers.get("host", "").lower() == mine["host"]
            and request.headers.get("tailscale-user-login", "").lower() == mine["login"])


FRAMES = "https://s.tradingview.com"  # the only outside page that may be shown inside ours; the Android app allows none


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Only this page may talk to the server: blocks other sites and DNS tricks.
    if request.headers.get("host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}") and not phone_allowed(request):
        return JSONResponse({"detail": "Local access only."}, 403)
    if request.url.path.startswith("/api/") and request.headers.get("x-desk") != "1":
        return JSONResponse({"detail": "Local access only."}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["Content-Security-Policy"] = f"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-src {FRAMES}; frame-ancestors 'none'"
    return response


@app.exception_handler(Exception)
async def on_error(request, exc):
    print(f"[{request.url.path}] {type(exc).__name__}: {exc}", flush=True)
    return JSONResponse({"detail": "The data source did not answer. Try again in a minute."}, 502)


STARTED = updater.current()  # the version now running; the folder may already hold a newer one
RESTART = None  # set by app.py: closes the program and opens it again


@app.post("/api/refresh")
def refresh_data():
    """Let the next fetch revalidate market data without dropping fallback values."""
    global refresh_time
    with _guard:
        now = time.monotonic()
        if not refresh_time or now - refresh_time >= 20:
            refresh_time = now
            for key in _locks:
                family = key[0] if isinstance(key, tuple) else key
                if family in {"movers", "heat", "feed", "mine", "ns", "n", "q", "trend", "i", "options", "gauge", "ivmine"}:
                    refresh_keys.add(key)
    return {"ok": True}


@app.get("/api/ui")
def get_ui():
    """Layout and preferences, shared by the computer and the phone."""
    sources = []
    for sid, (name, group, country, lang, feeds) in research.SOURCES.items():
        states = [FEED_STATE[u] for _, u in feeds if u in FEED_STATE]
        bad = bool(states) and all(x["error"] for x in states)
        sources.append({"id": sid, "name": name, "group": group, "topics": list(dict.fromkeys(t for t, _ in feeds)), "country": country, "language": english.LANGUAGES.get(lang), "bad": bad, "count": sum(x["count"] for x in states)})
    return {"prefs": ui_settings(), "sources": sources, "groups": research.GROUPS, "topics": research.TOPICS}


@app.post("/api/ui")
def put_ui(body: dict = Body()):
    # Merge each patch atomically across desktop and phone requests.
    with db_lock:
        return save_ui(body)


def save_ui(body):
    text = json.dumps({**ui_settings(), **body})
    if len(text) > 30000:
        raise HTTPException(400, "Too many settings.")
    if "greeting" in body or "trader" in body:
        prefs = json.loads(text)
        pair = [prefs.get("greeting", "Welcome"), prefs.get("trader", "Trader")]
        if not all(isinstance(s, str) for s in pair):
            raise HTTPException(400, "Invalid greeting.")
        temp = DATA / "welcome.tmp"
        temp.write_text(json.dumps(pair), encoding="utf-8")
        temp.replace(DATA / "welcome.json")
    put_setting("ui", text)
    return {"ok": True}


# Lines and boxes drawn on the price chart, one list for each symbol, apart from the preferences and their size limit.
DRAWINGS = "drawings:"


def drawings_key(symbol):
    s = symbol.strip().upper()
    if not s or len(s) > 24 or any(c.isspace() for c in s):
        raise HTTPException(400, "Unknown symbol.")
    return DRAWINGS + s


def drawing(x):
    """One shape as the page sends it, or an error."""
    def point(p):
        t, price = p
        if not all(math.isfinite(float(v)) for v in (t, price)):
            raise ValueError
        return [float(t), float(price)]

    if x["type"] not in ("line", "rect") or not re.fullmatch(r"#[0-9a-fA-F]{6}", x["color"]):
        raise ValueError
    return {"id": str(x["id"])[:20], "type": x["type"], "a": point(x["a"]), "b": point(x["b"]),
            "color": x["color"], "opacity": min(1.0, max(.05, float(x["opacity"])))}


@app.get("/api/drawings/{symbol}")
def get_drawings(symbol: str):
    return {"shapes": json.loads(setting(drawings_key(symbol)) or "[]")}


@app.post("/api/drawings/{symbol}")
def put_drawings(symbol: str, body: dict = Body()):
    key = drawings_key(symbol)
    try:
        shapes = body["shapes"]
        if not isinstance(shapes, list) or len(shapes) > 100:
            raise ValueError
        shapes = [drawing(x) for x in shapes]
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Invalid drawings, or more than 100 on one chart.")
    put_setting(key, json.dumps(shapes))
    return {"ok": True}


@app.get("/api/version")
def version():
    def run():
        try:
            return {"new": updater.available(), "online": True}
        except Exception:
            return {"new": None, "online": False}
    note = updater.state().get("note")
    found = cached("version", 900, run)
    ready = updater.current()
    return {"version": STARTED, "note": note, "can_restart": RESTART is not None, "online": found["online"], "new": found["new"] or (ready if ready != STARTED else None)}


@app.post("/api/update")
def update_now():
    if RESTART is None:
        raise HTTPException(400, "Close Desk Terminal and open it again: the update installs itself at the start.")
    threading.Timer(0.8, RESTART).start()
    return {"ok": True}


@app.get("/api/nyse")
def nyse_calendar():
    def official():
        return nyse.fetch()
    try:
        found = cached("nyse", 86400, official)
    except Exception:
        found = None
        _cache["nyse"] = (time.time() - 86400 + 1800, None)  # ask again in half an hour
    return nyse.calendar(found)


def trailing_closes(s):
    """Daily prices in the same quote units as the board."""
    t = yf.Ticker(s)
    h = t.history(period="3mo", interval="1d", auto_adjust=False)["Close"].dropna()
    scale = 0.01 if (t.history_metadata or {}).get("currency") == "GBp" else 1
    return h * scale


def trend_values(closes, period):
    if closes.empty:
        return None
    cutoff = closes.index[-1] - (pd.DateOffset(months=1) if period == "1M" else pd.DateOffset(days=7))
    base = closes.loc[:cutoff]
    if base.empty or base.iloc[-1] <= 0 or (cutoff - base.index[-1]).days > 7:
        return None
    return {"start": str(base.index[-1].date()), "values": [float(x) for x in closes.loc[base.index[-1]:]]}


@app.get("/api/trends")
def board_trends(symbols: str, period: str):
    if period not in ("1W", "1M"):
        raise HTTPException(400, "Invalid period.")

    def one(s):
        try:
            return s, trend_values(cached(("trend", s), 900, lambda: trailing_closes(s)), period)
        except Exception:
            return s, None

    want = [x for x in dict.fromkeys(symbols.split(",")) if SYMBOL.match(x)][:80]
    return dict(pool.map(one, want))


def stand_ins():
    """A short code, with an asterisk, for positions that are only known by an ISIN but follow something known."""
    rows = sql(f"select symbol, name, turbo_symbol from {shown()}")
    return {s: c for s, name, under in rows if (c := xray.stand_in(s, name, under))}


@app.get("/api/board")
def board(layout: bool = False):
    watch = sql("select symbol, name from watchlist order by pos, symbol")
    mine = sql(f"select symbol, any_value(name) from {shown()} where manual_price_eur is null group by symbol order by sum(cost_eur) desc")
    own = ui_settings().get("tapeOwn")
    own = [(x[0], str(x[1])[:60]) for x in own if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and SYMBOL.match(x[0])][:40] if isinstance(own, list) else []
    book = {} if layout else quotes([s for _, g in MARKETS for s, _ in g] + [s for s, _ in watch + mine + own])
    row = lambda s, n: {**(book.get(s) or {"symbol": s, "price": None}), "label": n}
    return {
        "codes": stand_ins(),
        "example": examples.EXAMPLES[setting("example")][0] if setting("example") else None,
        "markets": [{"title": t, "rows": [row(s, n) for s, n in g]} for t, g in MARKETS],
        "watchlist": [row(s, n) for s, n in watch],
        "portfolio": [row(s, n) for s, n in mine],
        "own": [row(s, n) for s, n in own],
    }


@app.get("/api/board-quotes")
def board_quotes(symbols: str):
    # Load charts independently of subscriptions so a slow market cannot block the board.
    return quotes([s for s in dict.fromkeys(symbols.split(",")) if SYMBOL.match(s)][:40])


@app.get("/api/stream")
async def stream(request: Request, symbols: str = "", focus: str = "", tiles: str = ""):
    """Push every price change to the page, one JSON object per line."""
    want = [x for x in dict.fromkeys(symbols.split(",")) if SYMBOL.match(x)][:200]
    near = [x for x in dict.fromkeys(focus.split(",")) if SYMBOL.match(x)][:30]
    primary = list(dict.fromkeys(near + want))
    background = [x for x in dict.fromkeys(tiles.split(",")) if SYMBOL.match(x) and x not in primary][:250]
    every = primary + background

    async def lines():
        hub.add(primary, near, background)
        try:
            last, beat, told = 0, 0.0, set()
            while not await request.is_disconnected():
                ticks = [t for t in (hub.ticks.get(x) for x in every) if t and t["seq"] > last]
                ringing = [a for a in RINGING if a["id"] not in told]
                told.update(a["id"] for a in ringing)
                if ticks:
                    last = max(t["seq"] for t in ticks)
                if ticks or ringing or time.time() - beat > 5:
                    beat = time.time()
                    yield json.dumps({"alerts": ringing, "ticks": ticks, "push": hub.last_push, "now": beat}) + "\n"
                await asyncio.sleep(0.10)
        finally:
            hub.drop(primary, near, background)
    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.post("/api/watch")
def watch_edit(body: dict = Body()):
    s = sym(body.get("symbol"))
    if body.get("remove"):
        sql("delete from watchlist where symbol=?", [s])
        return {"ok": True}
    try:
        q = quote(s)
    except Exception:
        raise HTTPException(404, f"{s} was not found on Yahoo Finance.")
    sql("insert or ignore into watchlist select ?, ?, coalesce(max(pos),0)+1 from watchlist", [s, q["name"]])
    return {"ok": True, "name": q["name"]}


@app.get("/api/quote/{s}")
def one_quote(s: str):
    try:
        return quote(sym(s))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(404, f"No price found for {s}. Search by company name to find the right symbol.")


@app.get("/api/search")
def search(q: str):
    q = q.strip()[:60]
    if not q:
        return []

    def run():
        found = yf.Search(q, max_results=8, news_count=0).quotes
        return [{"symbol": x["symbol"], "name": x.get("longname") or x.get("shortname") or "",
                 "exchange": x.get("exchDisp") or "", "type": x.get("typeDisp") or ""} for x in found if x.get("symbol")]
    return cached(("s", q.lower()), 3600, run)


# ---------------------------------------------------------------- charts

def yf_currency(s):
    """London shares are charted in pence but shown in pounds."""
    return "GBp" if s.endswith(".L") and quote(s)["currency"] == "GBP" else None


def daily(s):
    """Full daily history through OpenBB, mirrored into DuckDB."""
    def run():
        df = obb.equity.price.historical(s, provider="yfinance", start_date="1980-01-01").to_df()
        df = df[["open", "high", "low", "close", "volume"]].copy()
        if yf_currency(s) == "GBp" and df["close"].dropna().iloc[-1] > quote(s)["price"] * 20:
            df[["open", "high", "low", "close"]] /= 100
        if pd.isna(df["close"].iloc[-1]):
            # Yahoo leaves the last close empty for a while after the bell.
            df.iloc[-1, df.columns.get_loc("close")] = quote(s)["price"]
        df = df.dropna(subset=["open", "high", "low", "close"])
        df.index = pd.to_datetime(df.index).date
        df = df[~df.index.duplicated(keep="last")]
        rows = df.reset_index(names="date")
        rows.insert(0, "symbol", s)
        with db_lock:
            db.register("incoming", rows)
            db.execute("delete from prices where symbol=?", [s])
            db.execute("insert into prices select symbol, date, open, high, low, close, volume from incoming")
            db.unregister("incoming")
        return df
    return cached(("d", s), 900, run)


def time_zone(name):
    try:
        return ZoneInfo(name)
    except Exception:
        raise HTTPException(400, "Unknown time zone.")


INTRADAY = {"LIVE": ("1d", "1m"), "1D": ("1d", "5m"), "5D": ("5d", "15m"), "1M": ("1mo", "1h")}  # what Auto uses
PERIODS = {"LIVE": "1d", "1D": "1d", "5D": "5d", "1M": "1mo", "6M": "6mo", "YTD": "ytd", "1Y": "1y"}
STEPS = {"1m": 60, "2m": 120, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
CANDLES = {  # how far back Yahoo goes for each size
    "LIVE": ["1m", "2m", "5m", "15m", "30m"], "1D": ["1m", "2m", "5m", "15m", "30m", "1h"], "5D": ["1m", "2m", "5m", "15m", "30m", "1h", "4h"],
    "1M": ["5m", "15m", "30m", "1h", "4h", "1d"], "6M": ["1h", "4h", "1d", "1w"], "YTD": ["1h", "4h", "1d", "1w"], "1Y": ["1h", "4h", "1d", "1w"],
    "5Y": ["1d", "1w", "1mo"], "MAX": ["1d", "1w", "1mo"]}


def four_hours(h):
    """Join hourly candles in groups of four, starting again at each session."""
    group = (h.groupby(h.index.date).cumcount() % 4 == 0).cumsum()
    first = h.index[(~group.duplicated()).to_numpy()]
    out = h.groupby(group.to_numpy()).agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"), Volume=("Volume", "sum"))
    out.index = first
    return out


def period_base(closes, period, first_day=None):
    """The close a period's change is measured from, and its date.

    closes holds (date, close) pairs, oldest first. LIVE and 1D have no base of their own:
    they keep the change since the previous close that comes with every price.
    """
    if period in ("LIVE", "1D") or not len(closes):
        return {}
    last = closes.index[-1]
    days = {"6M": 182, "1Y": 365, "5Y": 1826}
    if period == "5D":
        start = first_day
    elif period == "1M":
        start = (pd.Timestamp(last) - pd.DateOffset(months=1)).date()
    elif period == "YTD":
        start = last.replace(month=1, day=1)
    else:
        start = last - timedelta(days=days[period]) if period in days else None
    before = closes[closes.index < start] if start else closes.iloc[:0]
    # A listing younger than the period is measured from its first close.
    day, close = (before.index[-1], before.iloc[-1]) if len(before) else (closes.index[0], closes.iloc[0])
    return {"base": float(close), "since": str(day)} if close > 0 else {}


# ---------------------------------------------------------------- dividends

def dividend_data(s):
    """What Yahoo knows about the dividends of a listing, refreshed every six hours."""
    def run():
        # Turbos, certificates and some ETPs have nothing to read. That is not a failure, and is told apart from one.
        nothing = {"currency": "EUR", "pays": [], "splits": [], "next_ex": None, "pay_date": None, "unlisted": True}
        code_only = bool(importer.ISIN.match(s))  # an ISIN with no market after it: a code from a broker file
        try:
            t = yf.Ticker(s)
        except ValueError:
            if code_only:
                return nothing
            raise
        h = t.history(period="max", auto_adjust=False, actions=True)
        if not len(h):
            # Yahoo knows the listing (it says what it is) but has no past prices for it.
            if code_only or (t.get_history_metadata() or {}).get("instrumentType"):
                return nothing
            raise ValueError("no history")
        unit = (t.get_history_metadata() or {}).get("currency") or "EUR"
        currency, scale = dividends.UNITS.get(unit, (unit, 1))
        column = lambda name, k: [(i.date(), float(v) * k) for i, v in h[name].items() if v > 0] if name in h else []
        out = {"currency": currency, "pays": column("Dividends", scale), "splits": column("Stock Splits", 1), "next_ex": None, "pay_date": None}
        if out["pays"] and out["pays"][-1][0] > date.today() - timedelta(days=400):
            try:
                c = t.calendar or {}
                out["next_ex"], out["pay_date"] = c.get("Ex-Dividend Date"), c.get("Dividend Date")
            except Exception:
                pass  # many listings have no calendar
        return out
    return cached(("div", s), 6 * 3600, run)


def dividend_tax():
    """The share of each dividend withheld as tax, as set in Customize."""
    try:
        v = float(str(ui_settings().get("dividendTax") or 0).replace(",", "."))
    except ValueError:
        return 0.0
    return min(100.0, max(0.0, v)) if math.isfinite(v) else 0.0


def dividend_report(table, only=None):
    """Dividends of every holding of a table, in euro, including positions since sold."""
    holdings, trades = {}, {}
    for platform, s, name, qty, manual in sql(f"select platform, symbol, name, quantity, manual_price_eur from {table} order by platform, symbol"):
        if manual is None:
            holdings[platform, s] = [name, qty]
    if table == "positions":
        for platform, s, name, day, side, qty in sql("select platform, symbol, name, date, side, quantity from trades order by date, id"):
            trades.setdefault((platform, s), []).append((day, side, qty))
            holdings.setdefault((platform, s), [name, 0.0])
        since_of = {(p, s): d for p, s, d in sql("select platform, symbol, since from holding_since")}
    else:
        start = date.fromisoformat(setting("example_date") or str(date.today()))
        since_of = {k: start for k in holdings}
    if only:
        holdings = {k: v for k, v in holdings.items() if k[1] == only}

    def fetch(s):
        try:
            d = dividend_data(s)
            if d["pays"]:
                euro_on(d["currency"], date.today())  # fails here rather than half way through
            return s, d
        except Exception:
            return s, None
    found = dict(pool.map(fetch, sorted({s for _, s in holdings})))

    today, keep = date.today(), 1 - dividend_tax() / 100
    rows, payments, failed, unlisted, undated = [], [], {}, {}, {}
    for (platform, s), (name, qty) in holdings.items():
        d, mine = found[s], trades.get((platform, s), [])
        if d is None:
            failed[s] = name
            continue
        if not d["pays"]:
            if d.get("unlisted"):
                unlisted[s] = name
            continue
        since_day = since_of.get((platform, s))
        row = {"platform": platform, "symbol": s, "name": name, "quantity": qty, "received": 0.0, "pending": 0.0, "since": clean(since_day),
               "currency": d["currency"], "year_per_share": dividends.last_year(d["pays"], today)}
        base = dividends.untraced(qty, mine, d["splits"])
        row["untraced"] = base
        # After a split the recorded purchases add up to more shares than the position shows.
        net = sum((q if side == "buy" else -q) * dividends.factor(d["splits"], day) for day, side, q in mine)
        row["check_split"] = bool(net > qty * (1 + 1e-6) + 1e-6 and any(day > mine[0][0] for day, _ in d["splits"]))
        row["needs_date"] = bool(base and not since_day and row["year_per_share"])
        try:
            row["yearly"] = qty * row["year_per_share"] * euro_on(d["currency"], today) * keep
            for e in dividends.events(d, qty, mine, since_day, today):
                euro = e["amount"] * euro_on(d["currency"], min(e["ex"], today)) * keep
                pending = e["status"] in ("due", "announced")
                row["pending" if pending else "received"] += euro
                payments.append({"platform": platform, "symbol": s, "name": name, "currency": d["currency"], "euro": euro,
                                 **{k: e[k] for k in ("shares", "per_share", "status", "estimated")}, "ex": str(e["ex"]), "pay": clean(e["pay"])})
        except Exception:
            failed[s] = name
            continue
        if row["needs_date"]:
            undated[s] = name
        if qty > 0 or row["received"] or row["pending"]:
            rows.append(row)
    payments.sort(key=lambda p: p["ex"], reverse=True)
    total = lambda k: sum(r[k] for r in rows)
    named = lambda found: [{"symbol": s, "name": n} for s, n in sorted(found.items(), key=lambda x: str(x[1]).lower())]
    return {"rows": rows, "payments": payments, "failed": named(failed), "unlisted": named(unlisted), "undated": named(undated),
            "tax": dividend_tax(), "received": total("received"),
            "pending": total("pending"), "yearly": total("yearly"), "needs_date": sum(r["needs_date"] for r in rows)}


@app.get("/api/dividends")
def my_dividends():
    return dividend_report(shown())


@app.post("/api/dividends/since")
def held_since(body: dict = Body()):
    """Since when the shares without a recorded purchase have been held."""
    platform, s = str(body.get("platform", "")).strip()[:40], sym(body.get("symbol"))
    if not body.get("since"):
        sql("delete from holding_since where platform=? and symbol=?", [platform, s])
        return {"ok": True}
    try:
        day = date.fromisoformat(str(body["since"]))
        if not date(1900, 1, 1) <= day <= date.today():
            raise ValueError
    except ValueError:
        raise HTTPException(400, "Write a date that is not in the future.")
    sql("insert or replace into holding_since values(?,?,?)", [platform, s, day])
    return {"ok": True}


@app.get("/api/dividends/{s}")
def company_dividends(s: str):
    """The dividends of any listing, and what the user's own holding of it received."""
    s = sym(s)
    try:
        d = dividend_data(s)
    except Exception:
        raise HTTPException(404, "No dividend data for this symbol.")
    today = date.today()
    pays = [(day, v) for day, v in d["pays"] if day <= today]
    years = Counter()
    for day, v in pays:
        years[day.year] += v
    per_year = dividends.last_year(pays, today)
    out = {"currency": d["currency"], "payments": [[str(day), v] for day, v in pays[::-1][:12]], "years": sorted(years.items(), reverse=True)[:6],
           "year_per_share": per_year, "yield": None, "next_ex": None, "pay_date": None, "mine": None}
    if d["next_ex"] and d["next_ex"] >= today:
        out["next_ex"] = str(d["next_ex"])
    if d["pay_date"] and d["pay_date"] >= today:
        out["pay_date"] = str(d["pay_date"])
    try:
        q = quote(s)
        if per_year and q["currency"] == d["currency"] and q["price"]:
            out["yield"] = per_year / q["price"] * 100
    except Exception:
        pass
    mine = dividend_report("positions", s)
    if mine["rows"]:
        out["mine"] = {k: mine[k] for k in ("received", "pending", "yearly", "needs_date", "tax")}
    return out


def with_dividends(s, out):
    """Add the dividends per share that went ex after the start of the period."""
    if "since" not in out:
        return out
    try:
        start = date.fromisoformat(out["since"])
        out["dividends"] = sum(v for day, v in dividend_data(s)["pays"] if start < day <= date.today())
    except Exception:
        pass  # the price change still shows
    return out


# How far back to read for the indicators of intraday candles. The source keeps 60 days of the shorter ones.
WARM = {"1m": "8d", "2m": "1mo", "5m": "60d", "15m": "60d", "30m": "60d", "1h": "2y", "4h": "2y"}


def intraday_bars(h, offset, scale):
    """Time, open, high, low, close, volume and the day of the exchange, which is when the VWAP starts again."""
    return [[int(i.timestamp()) + offset, clean(r.Open * scale), clean(r.High * scale), clean(r.Low * scale), clean(r.Close * scale), clean(r.Volume), i.toordinal()]
            for i, r in zip(h.index, h.itertuples())]


@app.get("/api/chart/{s}")
def chart(s: str, range: str = "1Y", tz: str = "America/New_York", candle: str = "auto", warm: bool = False):
    s, zone = sym(s), time_zone(tz)
    if range not in CANDLES or candle != "auto" and candle not in CANDLES[range]:
        raise HTTPException(400, "This candle size is not available for this period.")
    try:
        if range in INTRADAY and candle == "auto" or candle in STEPS:
            period = PERIODS[range]
            size = INTRADAY[range][1] if candle == "auto" else candle

            def run():
                step = "1h" if size == "4h" else size
                h = yf.Ticker(s).history(period=period, interval=step, auto_adjust=False, prepost=range == "LIVE").dropna(subset=["Close"])
                if not len(h) and range in ("LIVE", "1D"):  # market not open yet: show the last session
                    h = yf.Ticker(s).history(period="5d", interval=step, auto_adjust=False).dropna(subset=["Close"])
                    h = h[h.index.date == h.index[-1].date()] if len(h) else h
                if not len(h):
                    raise ValueError("empty")
                if size == "4h":
                    h = four_hours(h)
                # The chart library prints UTC, so shift the bars to the chosen time zone.
                offset = int(h.index[-1].to_pydatetime().astimezone(zone).utcoffset().total_seconds())
                scale = 0.01 if yf_currency(s) == "GBp" else 1
                return {"intraday": True, "offset": offset, "step": STEPS[size], "bars": intraday_bars(h, offset, scale), "first_day": h.index[0].date()}

            def earlier():
                step = "1h" if size == "4h" else size
                h = yf.Ticker(s).history(period=WARM[size], interval=step, auto_adjust=False, prepost=range == "LIVE").dropna(subset=["Close"])
                return four_hours(h) if size == "4h" and len(h) else h
            out = dict(cached(("i", s, range, tz, size), 20, run))
            if warm:  # candles before the period, so that an indicator has its history from the first one shown
                try:
                    scale = 0.01 if yf_currency(s) == "GBp" else 1
                    rows = intraday_bars(cached(("w", s, range == "LIVE", size), 600, earlier), out["offset"], scale)
                    out["before"] = [b for b in rows if b[0] < out["bars"][0][0]]
                except Exception:
                    out["before"] = []
            first_day = out.pop("first_day")
            if range not in ("LIVE", "1D"):
                try:
                    out.update(period_base(daily(s)["close"], range, first_day))
                    with_dividends(s, out)
                except Exception:
                    pass  # the chart still works, with the day's change only
            return out
        df = daily(s)
    except Exception:
        raise HTTPException(404, "No price history is available for this listing. The latest price still works.")
    ath, ath_date = float(df["high"].max()), str(df["high"].idxmax())
    first_day = df.index[max(0, len(df) - 5)]
    since = period_base(df["close"], range, first_day)
    if candle in ("1w", "1mo"):
        days = pd.to_datetime(pd.Series(df.index))
        first = (days - pd.to_timedelta(days.dt.weekday, unit="D") if candle == "1w" else days.dt.to_period("M").dt.to_timestamp()).dt.date.to_numpy()
        df = df.groupby(first).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
    return {"intraday": False, "size": candle if candle in ("1w", "1mo") else "1d", "ath": ath, "ath_date": ath_date, **with_dividends(s, since),
            "bars": [[str(i), clean(r.open), clean(r.high), clean(r.low), clean(r.close), clean(r.volume)]
                     for i, r in zip(df.index, df.itertuples())]}


# ---------------------------------------------------------------- company pages

@app.get("/api/profile/{s}")
def profile(s: str):
    s = sym(s)

    def run():
        out = {}
        for fn in (obb.equity.profile, obb.equity.fundamental.metrics):
            try:
                out.update({k: clean(v) for k, v in fn(s, provider="yfinance").to_df().iloc[0].to_dict().items()
                            if isinstance(clean(v), (str, int, float))})
            except Exception:
                pass
        try:
            t = yf.Ticker(s)
            goal = {k: clean(v) for k, v in (t.analyst_price_targets or {}).items()}
            if goal.get("mean"):
                out["targets"] = goal
            big = t.institutional_holders
            if big is not None and len(big):
                out["holders"] = [{"name": x["Holder"], "pct": clean(x["pctHeld"] * 100), "value": clean(x["Value"])} for x in big.head(8).to_dict("records")]
        except Exception:
            pass
        if not out:
            raise HTTPException(404, "No company profile for this symbol. ETFs, indices and currencies often have none.")
        return out
    out = cached(("p", s), 3600, run)
    if not out.get("market_cap"):  # Yahoo sent only a part: ask again in a minute
        _cache[("p", s)] = (time.time() - 3540, out)
    return out


# ---------------------------------------------------------------- quick details next to a name

def in_euro(value, currency):
    """An amount of the company's currency in euro, or None without an exchange rate."""
    if not value or not currency:
        return None
    code = "GBP" if currency == "GBp" else currency  # London quotes pence but reports market values in pounds
    try:
        rate = fx_to_eur(code, {} if code == "EUR" else {f"EUR{code}=X": quote(f"EUR{code}=X")})
    except Exception:
        return None
    return value * rate if rate else None


def holder_list(table):
    if table is None or not len(table):
        return []
    rows = [{"name": x["Holder"], "pct": clean(x["pctHeld"] * 100)} for x in table.head(8).to_dict("records")]
    return [r for r in rows if r["pct"] is not None]


def fund_peek(s, name, info):
    d = fund_data(s, name)
    rows = sorted(d["rows"], key=lambda r: -r["weight"])[:10] if d else []
    return {"kind": "fund", "name": name, "currency": info.get("currency"),
            "assets": clean(info.get("totalAssets")), "assets_eur": in_euro(clean(info.get("totalAssets")), info.get("currency")),
            "cost": clean(info.get("netExpenseRatio")),  # Yahoo gives a percentage
            "category": info.get("category"), "family": info.get("fundFamily"),
            "holdings": d and {"rows": [{"name": r["name"], "symbol": r.get("symbol"), "weight": r["weight"]} for r in rows],
                               "issuer": d["issuer"], "date": d["date"], "count": d["count"]}}


@app.get("/api/peek/{s}")
def peek(s: str):
    """A short summary of one security: its figures and who holds it, or what a fund holds."""
    s = sym(s)

    def run():
        name = quote_name(s) or s
        thing = xray.asset(s, name)
        if thing:
            return {"kind": "other", "about": f"This follows {thing[0]}, not a company, so there are no accounts or shareholders."}
        t = yf.Ticker(s)
        try:
            info = t.info or {}
        except Exception:
            info = {}
        kind = info.get("quoteType")
        if kind in ("ETF", "MUTUALFUND") or s in xray.FUNDS:
            return fund_peek(s, info.get("longName") or name, info)
        if kind and kind != "EQUITY":
            return {"kind": "other", "about": "This is not a company, so there are no accounts or shareholders."}
        out = dict(profile(s))
        out["kind"] = "company"
        out["currency"] = info.get("currency") or out.get("currency")
        out["market_cap_eur"] = in_euro(out.get("market_cap"), out["currency"])
        share = lambda k: None if info.get(k) is None else clean(info[k] * 100)
        out["insiders_pct"], out["institutions_pct"] = share("heldPercentInsiders"), share("heldPercentInstitutions")
        out.pop("holders", None)
        out.pop("long_description", None)
        try:
            out["institutions"], out["funds"] = holder_list(t.institutional_holders), holder_list(t.mutualfund_holders)
        except Exception:
            out["institutions"], out["funds"] = [], []
        return out
    out = cached(("peek", s), 3600, run)
    partial = (out["kind"] == "company" and not out.get("market_cap")) or (out["kind"] == "fund" and not out["holdings"])
    if partial:  # Yahoo or the issuer sent only a part: ask again in a minute
        _cache[("peek", s)] = (time.time() - 3540, out)
    return out


_edgar_ready = None


def sec_company(s):
    global _edgar_ready
    contact = setting("sec_contact")
    if not contact:
        raise HTTPException(428, "The SEC asks every program that reads its archive to give a contact email.")
    import edgar
    if _edgar_ready != contact:
        edgar.set_identity(f"Desk Terminal {contact}")
        _edgar_ready = contact

    def run():
        try:
            c = edgar.Company(s)
            return None if getattr(c, "not_found", False) else c
        except edgar.CompanyNotFoundError if hasattr(edgar, "CompanyNotFoundError") else LookupError:
            return None
    c = cached(("c", s), 86400, run) if not re.search(r"[.=^-]", s) else None
    if c is None:
        raise HTTPException(404, f"{s} does not file with the SEC. Only companies listed in the US do; ETFs, crypto and European listings are not covered.")
    return c


@app.post("/api/contact")
def contact(body: dict = Body()):
    email = str(body.get("email", "")).strip()
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}", email):
        raise HTTPException(400, "That does not look like an email address.")
    put_setting("sec_contact", email)
    return {"ok": True}


FORMS = {
    "10-K": "Annual report", "10-Q": "Quarterly report", "8-K": "Company event", "4": "Insider trade",
    "3": "New insider", "144": "Planned insider sale", "20-F": "Annual report (foreign)", "6-K": "Company update (foreign)",
    "40-F": "Annual report (Canada)", "DEF 14A": "Shareholder meeting", "S-1": "New share offering", "S-3": "Share offering registration",
    "424B5": "Share offering terms", "424B3": "Prospectus update", "424B2": "Prospectus update", "SCHEDULE 13G": "Large shareholder",
    "SCHEDULE 13D": "Activist shareholder", "SC 13G": "Large shareholder", "SC 13D": "Activist shareholder", "11-K": "Employee plan report",
}
ITEMS = {
    "1.01": "Major contract signed", "1.02": "Major contract ended", "1.03": "Bankruptcy", "1.05": "Cybersecurity incident",
    "2.01": "Acquisition or sale completed", "2.02": "Earnings results", "2.03": "New debt", "2.05": "Restructuring costs", "2.06": "Asset write-down",
    "3.01": "Delisting notice", "3.02": "New shares sold privately", "3.03": "Shareholder rights changed", "4.01": "Auditor changed",
    "4.02": "Past accounts not reliable", "5.01": "Change of control", "5.02": "Executive or director change", "5.03": "Bylaws changed",
    "5.07": "Shareholder vote", "7.01": "Investor disclosure", "8.01": "Other event",
}


@app.get("/api/filings/{s}")
def filings(s: str):
    s = sym(s)
    c = sec_company(s)

    def run():
        out = []
        for f in c.get_filings().head(80):
            base = f.form.replace("/A", "")
            items = [ITEMS[i] for i in re.split(r"[,\s]+", str(getattr(f, "items", "") or "")) if i in ITEMS]
            out.append({"form": f.form, "date": str(f.filing_date), "url": f.homepage_url,
                        "what": ", ".join(items) or FORMS.get(base, "Other document")})
        return out
    return {"company": c.name, "rows": cached(("f", s), 600, run)}


@app.get("/api/insiders/{s}")
def insiders(s: str):
    s = sym(s)
    c = sec_company(s)

    def run():
        failed = 0
        for f in c.get_filings(form="4").head(20):
            if sql("select 1 from insider_trades where accession=? limit 1", [f.accession_no]):
                continue
            try:
                d = f.obj().to_dataframe()
            except Exception:
                failed += 1
                continue
            for n, r in enumerate(d.to_dict("records")):
                num = lambda k: (lambda x: None if pd.isna(x) else float(x))(pd.to_numeric(r.get(k), errors="coerce"))
                day = pd.to_datetime(r.get("Date"), errors="coerce")
                sql("insert or ignore into insider_trades values(?,?,?,?,?,?,?,?,?,?,?,?)",
                    [f.accession_no, n, s, None if pd.isna(day) else day.date(), r.get("Insider"), r.get("Position"), r.get("Code"),
                     r.get("Description"), num("Shares"), num("Price"), num("Value"), f.homepage_url])
        return failed
    failed = cached(("in", s), 900, run)
    rows = sql("""select date, insider, any_value(position), code, any_value(description), sum(shares),
                  sum(value)/nullif(sum(case when value is not null then shares end),0), sum(value), any_value(url)
                  from insider_trades where symbol=? group by accession, date, insider, code
                  order by date desc nulls last limit 60""", [s])
    keys = ("date", "insider", "position", "code", "what", "shares", "price", "value", "url")
    return {"company": c.name, "failed": failed, "rows": [dict(zip(keys, map(clean, r))) for r in rows]}


STATEMENTS = {"income": "income_statement", "balance": "balance_sheet", "cash": "cashflow_statement"}


@app.get("/api/financials/{s}")
def financials(s: str, kind: str = "income"):
    s = sym(s)
    if kind not in STATEMENTS:
        raise HTTPException(400, "Unknown statement.")

    def from_sec():
        fin = sec_company(s).get_financials()
        d = getattr(fin, STATEMENTS[kind])().to_dataframe()
        d = d[~d["dimension"].astype(bool)]
        cols = [x for x in d.columns if re.match(r"\d{4}-\d\d-\d\d", str(x))][:4]
        rows = [{"label": r["label"], "level": int(r["level"] or 0), "head": bool(r["abstract"]),
                 "values": [clean(pd.to_numeric(r[x], errors="coerce")) for x in cols]} for _, r in d.iterrows()]
        rows = [r for r in rows if r["head"] or any(v is not None for v in r["values"])]
        if not cols or not any(not r["head"] for r in rows):
            raise ValueError("empty statement")
        return {"source": "SEC filing via edgartools", "cols": [x[:10] for x in cols], "rows": rows}

    def from_yahoo():
        fn = {"income": obb.equity.fundamental.income, "balance": obb.equity.fundamental.balance, "cash": obb.equity.fundamental.cash}[kind]
        d = fn(s, provider="yfinance", limit=4).to_df()
        cols = [str(x)[:10] for x in d.pop("period_ending")]
        rows = [{"label": k.replace("_", " ").capitalize(), "level": 0, "head": False, "values": [clean(v) for v in d[k]]}
                for k in d.columns if pd.api.types.is_numeric_dtype(d[k])]
        return {"source": "Yahoo Finance via OpenBB", "cols": cols, "rows": [r for r in rows if any(v is not None for v in r["values"])]}

    def run():
        try:
            return from_sec()
        except Exception:
            try:
                return from_yahoo()
            except Exception:
                raise HTTPException(404, "No financial statements for this symbol. ETFs, indices and crypto have none.")
    return cached(("fa", s, kind, bool(setting("sec_contact"))), 21600, run)


# ---------------------------------------------------------------- news

def brief(text):
    """The first lines of an article, only to recognise who it is about."""
    return text[:400] if isinstance(text, str) else ""


def company_news(symbols, limit):
    d = obb.news.company(",".join(symbols), provider="yfinance", limit=limit).to_df().reset_index()
    return [{"title": r["title"], "url": r["url"], "source": r.get("source") or "Yahoo Finance",
             "time": pd.Timestamp(r["date"]).timestamp(), "text": brief(r.get("summary")), "symbols": [x for x in str(r.get("symbol") or "").split(",") if x]}
            for r in d.to_dict("records")]


def plain(name):
    return re.sub(r"^the ", "", re.sub(r"\s*\(.*?\)", "", name).lower()).strip()


def merge_news(items):
    """Newest first, without doubles and without publishers that are switched off, however they arrive."""
    off = {plain(research.SOURCES[x][0]) for x in switched_off() if x in research.SOURCES}
    seen = {}
    for n in sorted(items, key=lambda x: -x["time"]):
        if plain(n["source"]) in off and n.get("sid") != "yahoo":  # Yahoo is a source of its own, with its own switch
            continue
        key = re.sub(r"\W+", "", n["title"].lower())
        if key in seen:
            seen[key]["symbols"] = sorted({*seen[key]["symbols"], *n["symbols"]})
        else:
            seen[key] = n
    return list(seen.values())


feed_pool = ThreadPoolExecutor(12)
share_pool = ThreadPoolExecutor(12)  # Yahoo's news on each share: many requests, which must not hold up the sources
NEWS_SOON, NEWS_MOST = 6, 14  # seconds: answer with what has arrived, and wait longer only if nothing has
FEED_STATE = {}  # source id: what happened the last time it was read


def switched_off():
    """Only the main group is on until the user chooses."""
    prefs = ui_settings()
    off = prefs.get("newsOff")
    off = {x for x in off if isinstance(x, str)} if isinstance(off, list) else set()
    return off if prefs.get("newsPlan") else off | {sid for sid, x in research.SOURCES.items() if x[1] != "main"}


def in_english(items, lang="en"):
    """Translate the headlines that are not in English. One that cannot be translated yet is left out and tried again later."""
    want = [n["title"] for n in items if lang != "en" or english.looks_foreign(n["title"])]
    if not want:
        return items
    known = {}
    for t in dict.fromkeys(want):
        row = sql("select english, language from translations where original=?", [t])
        if row:
            known[t] = row[0]
    fresh = english.translate([t for t in want if t not in known], lang if lang != "en" else "auto")
    for t, (e, found) in fresh.items():
        sql("insert or replace into translations values(?,?,?,?)", [t, e, found, time.time()])
    known |= fresh
    out, wanted = [], set(want)
    for n in items:
        if n["title"] not in wanted:
            out.append(n)
        elif n["title"] in known:
            e, found = known[n["title"]]
            if found == "en":
                out.append(n)
            else:
                out.append({**n, "title": e, "from": english.LANGUAGES.get(found, "another language"), "url": english.page(n["url"], found)})
    return out


def read_source(sid, url):
    """One feed, at most every 90 seconds (5 minutes for the less urgent ones, or after a failure)."""
    name, group, _, lang, _ = research.SOURCES[sid]
    broken = FEED_STATE.get(url)
    if broken and broken["error"] and time.time() - broken["time"] < (60 if broken["error"] == "RuntimeError" else 300):
        hit = _cache.get(("feed", url))
        return hit[1] if hit else []

    def run():
        items = [{**n, "sid": sid} for n in research.read_feed(name, url)]
        items = sorted((n for n in items if n["time"] < time.time() + 600), key=lambda n: -n["time"])[:40 if lang == "en" else 25]
        read, items = len(items), in_english(items, lang)
        if read and not items:
            raise RuntimeError("no translation")
        FEED_STATE[url] = {"time": time.time(), "error": None, "count": len(items)}
        return items
    try:
        return cached(("feed", url), 90 if group == "main" and "news.google.com" not in url else 300, run, stale=False)
    except Exception as e:
        print(f"[feed] {name}: {type(e).__name__}", flush=True)
        FEED_STATE[url] = {"time": time.time(), "error": type(e).__name__, "count": 0}
        hit = _cache.get(("feed", url))
        return hit[1] if hit else []


def arrived(jobs, soon, most):
    """The jobs that are done after a few seconds. The others carry on and are there at the next refresh."""
    start = time.monotonic()
    done, left = wait(jobs, timeout=soon)
    while left and not any(j.result() for j in done):
        more, left = wait(left, timeout=max(0, most - (time.monotonic() - start)), return_when=FIRST_COMPLETED)
        if not more:
            break
        done |= more
    return done


def gathered(jobs, soon, most):
    """Headlines of jobs {cache key: job}: the new ones, or the previous ones of a job still running. And how many are."""
    done = arrived(list(jobs.values()), soon, most)
    items = [n for key, j in jobs.items() for n in (j.result() if j in done else (_cache.get(key) or (0, []))[1])]
    return items, len(jobs) - len(done)


def headlines(topic=None):
    """Headlines of every source that is switched on. Slow ones are left for the next refresh."""
    off = switched_off()
    feeds = [(sid, url) for sid, (_, _, country, _, l) in research.SOURCES.items() if sid not in off
             for t, url in l if topic in (None, t) or topic == "World" and country != "United States"]
    items, late = gathered({("feed", url): feed_pool.submit(read_source, sid, url) for sid, url in feeds}, NEWS_SOON, NEWS_MOST)
    return tag([dict(n) for n in items]), late


def followed():
    """Everything in the portfolio and in the watchlist, whoever it belongs to."""
    return dict(sql("select symbol, name from watchlist")) | dict(sql(f"select symbol, name from {shown()} where manual_price_eur is null"))


PEOPLE, PEOPLE_LOCK = {}, threading.Lock()  # symbol: (read when, who leads it)


def leaders(symbols):
    """Who leads each company, as far as known. Missing ones are read from Yahoo in the background."""
    def read(want):
        for s in want:
            try:
                names = tickers.officers(yf.Ticker(s).info.get("companyOfficers"))
                sql("insert or replace into people values(?,?,?)", [s, json.dumps(names), time.time()])
                PEOPLE[s] = (time.time(), names)
            except Exception as e:
                print(f"[people] {s}: {type(e).__name__}", flush=True)
                PEOPLE[s] = (time.time() - 29 * 86400, PEOPLE[s][1])  # try again tomorrow

    with PEOPLE_LOCK:
        if not PEOPLE:
            PEOPLE.update({s: (t, json.loads(names)) for s, names, t in sql("select symbol, names, saved from people")})
        want = [s for s in symbols if time.time() - PEOPLE.get(s, (0, []))[0] > 30 * 86400 and not re.search(r"[=^-]", s)]
        for s in want:
            PEOPLE[s] = (time.time(), PEOPLE.get(s, (0, []))[1])
    if want:
        threading.Thread(target=read, args=(want,), daemon=True).start()
    return {s: PEOPLE.get(s, (0, []))[1] for s in symbols}


def news_words():
    """The words each person added for a symbol in Customize."""
    words = ui_settings().get("newsWords")
    return words if isinstance(words, dict) else {}


@app.get("/api/followed")
def followed_list():
    """The shares whose news the phone app can notify."""
    return [{"symbol": s, "name": n} for s, n in followed().items()]


def tag(items):
    """Add to each headline the symbols of the portfolio and of the watchlist that it names."""
    names = followed()
    found = tickers.rules(names, leaders(list(names)), news_words())
    out = []
    for n in items:
        n = dict(n)
        hits = tickers.find(found, n["title"], n.pop("text", ""))
        if hits:
            n["symbols"] = sorted({*n["symbols"], *hits})
        out.append(n)
    return out


@app.get("/api/newstags")
def news_tags():
    """What is recognised for each followed symbol, to show it in Customize."""
    names = followed()
    people, own = leaders(list(names)), news_words()
    return [{"symbol": s, "name": n, "words": tickers.words_for(s, n or s, people.get(s, ())), "own": own.get(s, "")} for s, n in sorted(names.items())]


@app.get("/api/topic/{name}")
def topic_news(name: str):
    if name not in research.TOPICS:
        raise HTTPException(404, "Unknown topic.")
    items, late = headlines(name)
    return {"items": merge_news(items)[:150], "late": late}


@app.get("/api/newsearch")
def newsearch(q: str, days: int = 30):
    q = q.strip()[:120]
    if not q:
        raise HTTPException(400, "Write what you are looking for.")
    days = min(max(days, 1), 365)
    return {"items": cached(("ns", q.lower(), days), 300, lambda: merge_news(tag(in_english(research.search_news(q, days)))))[:80]}


@app.get("/api/secsearch")
def secsearch(q: str, form: str = "", days: int = 365):
    q = q.strip()[:120]
    if not q:
        raise HTTPException(400, "Write what you are looking for.")
    if form not in ("", "8-K", "10-K", "10-Q", "S-1", "20-F", "6-K"):
        raise HTTPException(400, "Unknown document type.")
    contact = setting("sec_contact")
    if not contact:
        raise HTTPException(428, "The SEC asks every program that reads its archive to give a contact email.")
    try:
        return cached(("sec", q.lower(), form, days), 900, lambda: research.search_sec(q, form, min(max(days, 0), 9000), contact))
    except Exception:
        raise HTTPException(502, "The SEC search did not answer. It fails now and then: try again in a moment.")


def my_news():
    """Yahoo's headlines on each share of the portfolio and of the watchlist, and how many are still on their way."""
    if "yahoo" in switched_off():
        return [], 0
    want = []
    for s, n in followed().items():
        if re.search(r"[=^]|\.SG$", s) or s in xray.FUNDS or xray.asset(s, n) and not s.endswith(("-EUR", "-USD")):
            continue
        want.append(re.sub(r"-EUR$", "-USD", s))
    want = tuple(dict.fromkeys(want))[:60]

    def one(s):
        def run():
            return [{**x, "symbols": sorted({*x["symbols"], s}), "sid": "yahoo", "source": x["source"] if "yahoo" in x["source"].lower() else x["source"] + " via Yahoo Finance"} for x in in_english(company_news([s], 6))]
        try:
            return cached(("mine", s), 240, run)
        except Exception:
            return []
    items, late = gathered({("mine", s): share_pool.submit(one, s) for s in want}, NEWS_SOON, NEWS_MOST)
    back = {s: s2 for s2 in followed() for s in [re.sub(r"-EUR$", "-USD", s2)]}
    return tag([{**x, "symbols": [back.get(y, y) for y in x["symbols"]]} for x in items]), late


@app.get("/api/news")
def news():
    """Everything at once, for the side panel."""
    mine = pool.submit(my_news)
    items, late = headlines()
    mine, more = mine.result()
    late += more
    if not items and not mine and not set(research.SOURCES).difference(switched_off()):
        return {"late": late, "items": []}
    if not items and not mine:
        raise HTTPException(502, "No news arrived. Check the connection, or switch on some sources on the NEWS page.")
    recent, seen, out = time.time() - 5 * 86400, {}, []
    for n in merge_news(mine + items):
        seen[n["source"]] = seen.get(n["source"], 0) + 1
        if recent < n["time"] < time.time() + 600 and (seen[n["source"]] <= 15 or n["symbols"]):  # no single source may fill the list
            out.append(n)
    return {"late": late, "items": out[:220]}


@app.get("/api/news/mine")
def news_mine():
    """Only headlines about the portfolio and the watchlist."""
    mine = pool.submit(my_news)
    ours = set(followed())
    items, late = headlines()
    mine, more = mine.result()
    items = [n for n in items if n["symbols"]] + mine
    return {"items": [n for n in merge_news(items) if ours & set(n["symbols"])][:200], "late": late + more}


@app.get("/api/news/{s}")
def news_for(s: str):
    s = sym(s)
    try:
        return {"failed": 0, "items": cached(("n", s), 180, lambda: merge_news(tag(in_english(company_news([s], 40)))))}
    except Exception:
        raise HTTPException(404, f"No recent headlines for {s}.")


def insight_closes(s):
    def run():
        df = daily(s)
        return [(date.fromisoformat(str(i)[:10]), float(c)) for i, c in df["close"].dropna().items()]
    return cached(("ins-c", s), 900, run)


def company_facts(s):
    """Each part is read on its own: a source that does not answer only leaves its sentence out."""
    t, out = yf.Ticker(s), {}

    def part(name, fn):
        try:
            out[name] = fn()
        except Exception:
            pass
    part("info", lambda: t.info or {})
    info = out.get("info") or {}
    if not info.get("quoteType"):  # Yahoo sometimes refuses the details: the search still knows the kind and name
        def listed():
            q = next(q for q in yf.Search(s, max_results=3, news_count=0).quotes if q["symbol"] == s)
            return {**info, "quoteType": q.get("quoteType"), "longName": q.get("longname") or q.get("shortname")}
        part("info", listed)
    kind = out.get("info", {}).get("quoteType")
    if kind == "EQUITY":
        def past():
            table = t.get_earnings_dates(limit=8)
            for moment, row in table.sort_index(ascending=False).iterrows():
                reported, expected = clean(row.get("Reported EPS")), clean(row.get("EPS Estimate"))
                if reported is not None and moment.timestamp() <= time.time():
                    return moment.date(), reported, expected
        part("past", past)
        part("calendar", lambda: t.calendar or {})
    if kind in ("EQUITY", "ETF"):
        def event():
            r = YfData().get("https://query2.finance.yahoo.com/ws/insights/v2/finance/insights", params={"symbol": s})
            found = r.json()["finance"]["result"].get("sigDevs") or []
            return max(found, key=lambda x: x["date"]) if found else None
        part("event", event)
    return out


def insight_news(s, words):
    """Yahoo's latest headlines, plus a month of Google News when the company has a name to search for."""
    items = []
    try:
        items += company_news([s], 20)
    except Exception:
        pass
    if words:
        try:
            items += research.search_news(f'"{words}"', 30)
        except Exception:
            pass
    return merge_news(tag(in_english(items)))


@app.get("/api/insight/{s}")
def market_insight(s: str):
    s = sym(s)

    def run():
        today = date.today()
        facts = company_facts(s)
        info = facts.get("info") or {}
        kind = info.get("quoteType")
        try:
            closes = insight_closes(s)
        except Exception:
            closes = []
        index = None
        mark = insight.benchmark(s) if kind == "EQUITY" else None
        if mark:
            try:
                index = (mark[1], insight_closes(mark[0]))
            except Exception:
                pass
        words = tickers.nickname(info.get("longName") or info.get("shortName") or "") if kind == "EQUITY" else ""
        news = insight_news(s, words) if closes or info else []
        calendar_ = facts.get("calendar") or {}
        upcoming = next((d for d in calendar_.get("Earnings Date") or [] if d >= today), None)
        results = insight.results_line(facts.get("past"), upcoming, calendar_.get("Is Earnings Date Estimate"), today)
        price = insight.price_line(closes, today, index)
        analysts = insight.analysts_line(info.get("targetMeanPrice"), info.get("regularMarketPrice") or info.get("currentPrice"),
                                         info.get("numberOfAnalystOpinions")) if kind == "EQUITY" else None
        move = insight.biggest_day(closes, today)
        if move:
            move = {"day": str(move["day"]), "pct": move["pct"], "items": insight.relevant(insight.around(news, move["day"]), words, 2)}
        event = facts.get("event")
        recent = insight.iso_day(event["date"]) if event else None
        event = {"date": str(recent), "title": event["headline"]} if recent and recent >= today - timedelta(days=90) else None
        return {"summary": [x for x in (price, results) if x],
                "facts": [x for x in (analysts, insight.dividend_line(calendar_.get("Ex-Dividend Date"), today)) if x],
                "event": event, "move": move, "items": insight.relevant(news, words, 5)}
    out = cached(("insight", s), 900, run)
    if not out["summary"] or not out["facts"]:  # Yahoo sent only a part: ask again in a while
        _cache[("insight", s)] = (time.time() - 780, out)
    return out


def exchange_zone(s):
    def run():
        t = yf.Ticker(s)
        t.history(period="5d")
        return t.get_history_metadata()["exchangeTimezoneName"]
    try:
        return ZoneInfo(cached(("tz", s), 86400, run))
    except Exception:
        return ZoneInfo("America/New_York")


@app.get("/api/tradingview/{s}")
def tradingview_symbol(s: str):
    s, exchange = sym(s), None
    if tradingview.needs_exchange(s):
        def run():
            t = yf.Ticker(s)
            t.history(period="5d")
            return t.get_history_metadata()["exchangeName"]
        try:
            exchange = cached(("tvx", s), 86400, run)
        except Exception:
            raise HTTPException(502, "The exchange of this symbol is not known yet. Try again in a minute.")
    return tradingview.chart(s, exchange)


def filing_marks(s, zone):
    """The latest reports and announcements, at the moment the SEC accepted them."""
    c = sec_company(s)

    def run():
        out = []
        for f in [f for f in c.get_filings().head(80) if f.form.replace("/A", "") in marks.FILING_FORMS][:24]:
            items = [ITEMS[i] for i in re.split(r"[,\s]+", str(getattr(f, "items", "") or "")) if i in ITEMS]
            title = f"{f.form}: {', '.join(items) or FORMS.get(f.form.replace('/A', ''), 'Other document')}"
            try:
                out.append(marks.timed("filings", f.accepted_at, zone, title, "SEC EDGAR", url=f.homepage_url))
            except Exception:
                out.append(marks.dated("filings", f.filing_date, title, "SEC EDGAR", url=f.homepage_url))
        return out
    return cached(("ev-f", s), 900, run)


@app.get("/api/events/{s}")
def events(s: str, kinds: str = ""):
    """What happened around a price: only the kinds asked for, each with its own source."""
    s, kinds = sym(s), marks.wanted(kinds)
    zone = exchange_zone(s) if kinds else None
    items, notes = [], []
    for kind in kinds:
        try:
            if kind == "trades":
                items += marks.trades(sql("select date, side, quantity, amount_eur, platform, at_time from trades where symbol=? order by date", [s]))
            elif kind == "earnings":
                items += cached(("ev-e", s), 21600, lambda: marks.earnings(yf.Ticker(s).get_earnings_dates(limit=24), zone, time.time()))
            elif kind == "filings":
                items += filing_marks(s, zone)
            else:
                items += marks.news(cached(("n", s), 180, lambda: merge_news(tag(in_english(company_news([s], 40)))))[:40], zone)
                notes.append("News covers only the latest headlines, so older candles have none.")
        except HTTPException as e:
            notes.append("Filings need a contact email: open the CF page once and give it." if e.status_code == 428 else f"Filings: {e.detail}")
        except Exception:
            notes.append(f"{kind.capitalize()} could not be loaded for {s}.")
    return {"items": items, "notes": notes}


# ---------------------------------------------------------------- screens

@app.get("/api/movers")
def movers():
    def one(key):
        rows = yf.screen(key, count=20)["quotes"]
        return [{"symbol": q["symbol"], "name": q.get("shortName") or "", "price": q.get("regularMarketPrice"),
                 "pct": q.get("regularMarketChangePercent"), "volume": q.get("regularMarketVolume"), "cap": q.get("marketCap")} for q in rows]

    keys = {"Gainers": "day_gainers", "Losers": "day_losers", "Most active": "most_actives", "Small-cap gainers": "small_cap_gainers"}
    groups = []
    for title, key in keys.items():
        try:
            rows = cached(("movers", key), 120, lambda: one(key), stale=False)
        except Exception:
            rows = []  # one unavailable ranking should not take down the other three
        groups.append({"title": title, "rows": rows})
    if not any(group["rows"] for group in groups):
        raise HTTPException(502, "Rankings unavailable. Try again in a minute.")
    return groups


def rule_drop():
    """Percentage below the all-time high that the user chose for the rule; 60 until changed."""
    try:
        n = float(str(ui_settings().get("ruleDrop", 60)).replace(",", "."))
    except ValueError:
        return 60
    return n if 1 <= n <= 99 else 60


@app.get("/api/rule")
def rule():
    """Distance of every followed share from the rule line below its all-time high."""
    keep = 1 - rule_drop() / 100
    names = dict(sql(f"select symbol, name from {shown()} where manual_price_eur is null")) | dict(sql("select symbol, name from watchlist"))
    held = {r[0] for r in sql(f"select symbol from {shown()}")}

    def one(s):
        try:
            d, q = daily(s), quote(s)
            ath = max(float(d["high"].max()), q["price"])
            return {"symbol": s, "name": names[s], "price": q["price"], "currency": q["currency"], "ath": ath, "ath_date": str(d["high"].idxmax()),
                    "down": (q["price"] / ath - 1) * 100, "target": ath * keep, "gap": (ath * keep / q["price"] - 1) * 100, "held": s in held}
        except Exception:
            return {"symbol": s, "name": names[s], "price": None, "held": s in held}
    rows = list(pool.map(one, names))
    return sorted(rows, key=lambda r: r.get("down", 999))


YAHOO_BUSY = "Yahoo Finance refused this request for now. Wait a minute and try again."


@app.post("/api/screener")
def screener(body: dict = Body()):
    f = {"region": body.get("region", "us"), "sector": body.get("sector") or ""}
    if f["region"] not in research.REGIONS or (f["sector"] and f["sector"] not in research.SECTORS):
        raise HTTPException(400, "Unknown region or sector.")
    for k in ("cap_min", "cap_max", "price_max", "pe_max", "growth_min", "short_min", "drop_min"):
        v = body.get(k)
        if v is not None:
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                raise HTTPException(400, "Filters must be numbers.")
            f[k] = v
    try:
        return cached(("scr", json.dumps(f, sort_keys=True)), 300, lambda: research.screener(f))
    except Exception:
        raise HTTPException(502, YAHOO_BUSY)


@app.get("/api/heat")
def heat():
    def run():
        out = []
        for j in [pool.submit(research.heat_sector, x) for x in research.SECTORS]:
            try:
                out.append(j.result(timeout=60))
            except Exception:
                pass
        if len(out) < 6:
            raise HTTPException(502, YAHOO_BUSY)
        return out
    return cached("heat", 90, run)


@app.get("/api/holders")
def holders():
    return [{"title": t, "rows": [{"name": n, "cik": c} for n, c in g]} for t, g in research.HOLDERS]


@app.get("/api/holdings/{cik}")
def holdings(cik: str):
    if cik not in {c for _, g in research.HOLDERS for _, c in g}:
        raise HTTPException(404, "Unknown holder.")
    sec_company("AAPL")  # makes sure the SEC contact is set
    return cached(("13f", cik), 43200, lambda: research.holdings(cik))


@app.get("/api/multi")
def multi(symbols: str, tz: str = "America/New_York"):
    """Today's minute line for several symbols."""
    def one(s):
        try:
            d = chart(s, "LIVE", tz)
            q = quote(s)
            return {"symbol": s, "name": q["name"], "price": q["price"], "pct": q["pct"], "prev": q["price"] - (q["change"] or 0), "currency": q["currency"],
                    "time": q.get("time"), "how": q.get("how"), "offset": d["offset"], "step": d["step"], "bars": [[b[0], b[4]] for b in d["bars"]]}
        except Exception:
            return {"symbol": s, "bars": []}
    want = [x for x in dict.fromkeys(symbols.upper().split(",")) if SYMBOL.match(x)][:12]
    return list(pool.map(one, want))


@app.get("/api/compare")
def compare(symbols: str):
    want = [x for x in dict.fromkeys(symbols.upper().replace(" ", ",").split(",")) if SYMBOL.match(x)][:8]
    if not want:
        raise HTTPException(400, "Write at least one symbol.")

    def one(s):
        try:
            df = daily(s)
            q = quote(s)
            try:
                p = profile(s)
            except Exception:
                p = {}
            keys = ("market_cap", "pe_ratio", "forward_pe", "revenue_growth", "gross_margin", "profit_margin", "return_on_equity", "debt_to_equity", "dividend_yield")
            return {"symbol": s, "name": q["name"], "price": q["price"], "pct": q["pct"], "currency": q["currency"],
                    "bars": [[str(i), float(v)] for i, v in df["close"].tail(1300).items()], **{k: p.get(k) for k in keys}}
        except Exception:
            return {"symbol": s, "bars": []}
    return list(pool.map(one, want))


@app.get("/api/calendar")
def calendar():
    def mine():
        out = []
        names = dict(sql(f"select symbol, name from {shown()} where manual_price_eur is null")) | dict(sql("select symbol, name from watchlist"))
        shares = {s: n for s, n in names.items() if not re.search(r"[=^-]|\.SG$|\.DE$", s)}

        def one(s):
            try:
                c = yf.Ticker(s).calendar or {}
                days = [d for d in c.get("Earnings Date") or [] if d >= date.today()]
                return {"symbol": s, "name": shares[s], "date": str(days[0]), "eps": clean(c.get("Earnings Average")), "revenue": clean(c.get("Revenue Average"))} if days else None
            except Exception:
                return None
        out = [x for x in pool.map(one, shares) if x]
        return sorted(out, key=lambda x: x["date"])
    try:
        events = cached("eco", 1800, research.economic_calendar)
    except Exception:
        events = None
    return {"events": events, "earnings": cached("earnings", 3600, mine)}


# ---------------------------------------------------------------- portfolio

def valued(table):
    """The positions of a table, with the price and the value in euro of each."""
    rows = sql(f"""select platform, symbol, name, quantity, cost_eur, manual_price_eur, manual_date, turbo_symbol, turbo_side, turbo_ratio, turbo_start
                  from {table} order by platform, symbol""")
    book = quotes([r[1] for r in rows if r[5] is None] + [r[7] for r in rows if r[7]])
    need = {q["currency"] for q in book.values() if q and q["currency"] not in (None, "EUR")}
    others = sql("select id, platform, name, kind, currency, amount, cost_eur, updated from holdings order by platform, name") if table == "positions" else []
    need |= {r[4] for r in others if r[4] != "EUR"}
    book |= quotes([f"EUR{c}=X" for c in need])
    out = []
    for platform, s, name, qty, cost, manual, manual_date, under, side, ratio, start in rows:
        r = {"platform": platform, "symbol": s, "name": name, "quantity": qty, "cost": cost, "manual": manual is not None,
             "manual_date": clean(manual_date), "manual_price": manual, "price": None, "currency": "EUR", "value": None, "day": None, "pct": None, "rate": 1, "time": None}
        q = book.get(s)
        if manual is not None:
            r |= {"price": manual, "value": qty * manual}
            u = book.get(under) if under else None
            rate = fx_to_eur(u["currency"], book) if u else None
            if rate:  # follow the underlying from the price typed by hand
                r["turbo"] = {"symbol": under, "side": side, "ratio": ratio, "start": start, "rate": rate}
                r["price"] = max(0.0, manual + side * (u["price"] - start) * ratio * rate)
                r["value"] = qty * r["price"]
        elif q:
            rate = fx_to_eur(q["currency"], book)
            r |= {"price": q["price"], "currency": q["currency"], "pct": q["pct"], "time": q["time"]}
            if rate:
                r["rate"] = rate
                r["value"] = qty * q["price"] * rate
                r["day"] = qty * q["change"] * rate if q["change"] is not None else None
        r["money"] = (xray.asset(s, name) or ("", ""))[1] == "Money market"
        out.append(r)
    return out + [holding_row(r, book) for r in others]


def holding_row(row, book):
    """A holding counts one unit of its currency at a time: only the exchange rate can move it."""
    number, platform, name, kind, currency, amount, cost, updated = row
    rate = fx_to_eur(currency, book)
    common = {"platform": platform, "symbol": f"@{number}", "id": number, "kind": kind, "label": HOLDING_KINDS.get(kind, "Other"), "name": name,
              "quantity": amount, "manual": True, "manual_date": clean(updated), "manual_price": None, "currency": currency, "pct": None, "time": None}
    if kind == "closed":  # already gone from the accounts: a result, not something held. Its euro amount stays as recorded.
        return {**common, "cost": 0.0, "value": 0.0, "result": cost, "price": None, "rate": 1, "day": None, "money": False}
    day = None
    if rate and currency != "EUR":
        q = book[f"EUR{currency}=X"]
        if q.get("change") is not None and q["price"] != q["change"]:
            day = amount * (rate - 1 / (q["price"] - q["change"]))
    return {**common, "cost": cost, "price": 1.0, "money": kind in BALANCES or kind == "money",
            "value": amount * rate if rate else None, "day": day, "rate": rate or 1}


BALANCES = ("cash", "deposit")
HOLDING_KINDS = {"cash": "Cash", "money": "Money market", "deposit": "Deposit account", "bond": "Bond", "pension": "Pension fund", "other": "Other (derivatives and more)", "closed": "Closed gain or loss"}
SIGNED = ("other", "closed")  # these may be below zero


@app.get("/api/portfolio")
def portfolio():
    out = valued(shown())
    example = setting("example")
    return {"rows": out, "example": example and {"id": example, "name": examples.EXAMPLES[example][0], "about": examples.EXAMPLES[example][1], "date": setting("example_date"),
                                                 "years": int(setting("example_years") or 1), "own": sql("select count(*) from positions")[0][0]}}


# ---------------------------------------------------------------- since the last visit

VISITS_KEPT = 10
visit_lock = threading.Lock()


def snapshot_now():
    """The user's own positions and entries as they are now. Never an example."""
    positions = []
    for r in valued("positions"):
        if r.get("kind") == "closed":
            continue
        note = "" if r.get("kind") else "estimated" if r.get("turbo") else "typed price" if r["manual"] else "delayed" if r["symbol"].endswith("=F") else ""
        positions.append({"platform": r["platform"], "symbol": r["symbol"], "name": r["name"], "quantity": r["quantity"], "currency": r["currency"],
                          "price": r["price"] if r["value"] is not None else None, "rate": r["rate"], "time": r["time"], "note": note})
    trades = [{"platform": p, "symbol": s, "name": n, "date": str(d), "side": side, "quantity": q, "euro": e}
              for p, s, n, d, side, q, e in sql("select platform, symbol, name, date, side, quantity, amount_eur from trades order by id")]
    return {"taken": time.time(), "positions": positions, "trades": trades}


def away_after():
    """Seconds without activity after which the next use counts as a new visit."""
    try:
        minutes = int(ui_settings().get("awayAfter", 30))
    except (TypeError, ValueError):
        minutes = 30
    return max(5, minutes) * 60


def last_visits():
    return [(number, seen, json.loads(data)) for number, seen, data in sql("select id, seen, data from visits order by id desc limit 2")]


@app.post("/api/visit")
def visit():
    """The page calls this while someone is using it. The last state of each visit is kept."""
    now = snapshot_now()
    with visit_lock:
        rows = last_visits()
        if rows and now["taken"] - rows[0][1] < away_after():
            number, _, saved = rows[0]
            earlier = {(p["platform"], p["symbol"]): p for p in saved["positions"]}
            for p in now["positions"]:  # a quote that fails now must not erase the one seen a few minutes ago
                old = earlier.get((p["platform"], p["symbol"]))
                if p["price"] is None and old and old["price"] is not None:
                    p |= {k: old[k] for k in ("price", "rate", "currency", "time")}
            sql("update visits set seen=?, data=? where id=?", [now["taken"], json.dumps(now), number])
        elif rows or now["positions"]:
            sql("insert into visits(seen, data) values(?,?)", [now["taken"], json.dumps(now)])
            sql(f"delete from visits where id not in (select id from visits order by id desc limit {VISITS_KEPT})")
    return {"ok": True}


@app.get("/api/since")
def since_last_visit():
    """Compare now with the end of the previous visit. Reading never records anything."""
    rows = last_visits()
    if rows and time.time() - rows[0][1] < away_after():
        rows = rows[1:]  # the latest one is the visit going on
    now = snapshot_now()
    out = {"now": now["taken"], "positions": len(now["positions"])}
    if not rows:
        return {**out, "then": None}
    then = rows[0][2]
    day = datetime.fromtimestamp(then["taken"]).date().isoformat()
    try:
        paid = [p["euro"] for p in dividend_report("positions")["payments"] if day < p["ex"] <= date.today().isoformat()]
    except Exception:
        paid = None
    return {**out, "then": then["taken"], "dividends": None if paid is None else sum(paid), **since.compare(then, now, day)}


# ---------------------------------------------------------------- example portfolios

@app.get("/api/examples")
def list_examples():
    return [{"id": k, "name": n, "about": about, "parts": [[kind, w] for (_, _, kind), w in parts]} for k, (n, about, parts) in examples.EXAMPLES.items()]


@app.post("/api/example")
def show_example(body: dict = Body()):
    """Look at an example, or go back. The user's own positions are never touched."""
    which = body.get("id") or ""
    if not which:
        put_setting("example", "")
        return {"ok": True}
    if which not in examples.EXAMPLES:
        raise HTTPException(404, "Unknown example.")
    name, _, parts = examples.EXAMPLES[which]
    years = body.get("years", examples.YEARS[0])
    if years not in examples.YEARS:
        raise HTTPException(400, "Choose 1, 5 or 10 years.")
    today = date.today()
    start = today.replace(year=today.year - years, day=min(today.day, 28) if today.month == 2 else today.day)

    def bought(part):
        fund = part[0]
        try:
            return fund, price_on(fund[0], start)[0]
        except IndexError:  # no prices that far back: the fund did not exist yet
            if fund[0] not in examples.OLDER:
                raise
            fund = examples.OLDER[fund[0]]
            return fund, price_on(fund[0], start)[0]
    try:
        funds = list(pool.map(bought, parts))
    except Exception:
        raise HTTPException(502, "Yahoo Finance did not send the prices of that date. Try again in a minute.")
    sql("delete from example_positions")
    for (_, weight), ((s, fund, _), price) in zip(parts, funds):
        cost = examples.START * weight / 100
        sql("insert into example_positions(platform, symbol, name, quantity, cost_eur) values(?,?,?,?,?)", ["Example: " + name, s, fund, cost / price, cost])
    put_setting("example_date", str(start))
    put_setting("example_years", str(years))
    put_setting("example", which)
    return {"ok": True}


# ---------------------------------------------------------------- files from banks and brokers

IMPORTS = {}  # the last files read, waiting for the user's confirmation


def listing(e):
    """(symbol, name, sure) on Yahoo Finance for a line of a file."""
    if coin := importer.crypto(e):
        return coin, e["name"], True
    if e["isin"]:
        saved = sql("select symbol from isins where isin=?", [e["isin"]])
        if saved:
            return saved[0][0], e["name"], True
        found = search(e["isin"])
        if e["currency"] == "EUR" and not e["isin"].startswith("US"):  # the same fund is often listed in several currencies
            found.sort(key=lambda x: not x["symbol"].endswith((".DE", ".MI", ".PA", ".AS")))
        if found:
            return found[0]["symbol"], found[0]["name"], True
    s = e["symbol"].lstrip(".")
    if s and SYMBOL.match(s) and not e["isin"]:
        hit = next((x for x in search(s) if x["symbol"] == s), None)
        if hit:
            return s, hit["name"], True
    if e["isin"] or not e["name"]:
        return None, e["name"], False
    found = search(e["name"])
    return (found[0]["symbol"], found[0]["name"], False) if found else (None, e["name"], False)


@app.post("/api/import/read")
def read_import(body: dict = Body()):
    """Understand a file and show what would be added. Nothing is saved here."""
    old = IMPORTS.get(body.get("id"))
    try:
        data = old["data"] if old else base64.b64decode(str(body.get("data") or ""), validate=True)
        columns = body.get("columns")
        d = importer.parse(data, columns if isinstance(columns, dict) else None, body.get("month_first"))
    except importer.Unreadable as e:
        raise HTTPException(400, str(e))
    except (ValueError, TypeError, binascii.Error):
        raise HTTPException(400, "This file cannot be read.")
    number = body["id"] if old else secrets.token_hex(8)
    IMPORTS[number] = {"data": data, **d}
    while len(IMPORTS) > 4:
        IMPORTS.pop(next(iter(IMPORTS)))
    groups = {}
    for e in d["entries"]:
        groups.setdefault(importer.key(e), []).append(e)

    def one(item):
        k, rows = item
        try:
            s, name, sure = listing(rows[0])
        except Exception:
            s, name, sure = None, rows[0]["name"], False
        left = sum(-e["quantity"] if e["side"] == "sell" else e["quantity"] for e in rows)
        return {"key": k, "isin": rows[0]["isin"], "name": rows[0]["name"], "symbol": s, "found": name if s else None, "sure": sure, "buys": sum(e["side"] == "buy" for e in rows),
                "sells": sum(e["side"] == "sell" for e in rows), "quantity": 0 if abs(left) < 1e-6 else left, "guessed": any(e["guessed"] for e in rows)}
    width = max([len(d["header"])] + [len(r) for r in d["rows"][:200]])
    label = lambda i: str(d["header"][i] if i < len(d["header"]) else "").strip()[:40] or f"Column {i + 1}"
    dates = [e["date"] for e in d["entries"] if e["date"]]
    return {"id": number, "kind": d["kind"], "assets": list(pool.map(one, groups.items())), "count": len(d["entries"]), "skipped": sorted(d["skipped"].items(), key=lambda x: -x[1]),
            "headers": [label(i) for i in range(width)][:60], "columns": d["columns"], "labels": importer.LABELS, "month_first": d["month_first"],
            "sample": [[str(c)[:40] for c in r[:60]] for r in d["rows"][:4]], "from": str(min(dates)) if dates else None, "to": str(max(dates)) if dates else None,
            "platforms": [r[0] for r in sql("select distinct platform from positions union select distinct platform from trades order by 1")]}


def euro_on(currency, day):
    """Like eur_rate, with one download for all the dates of a file."""
    if currency == "EUR":
        return 1.0
    if currency == "GBX":
        return euro_on("GBP", day) / 100
    h = cached(("fx", currency), 6 * 3600, lambda: yf.Ticker(f"EUR{currency}=X").history(period="max")["Close"].dropna())
    h = h[h.index.date <= day]
    if not len(h):
        raise ValueError("no exchange rate")
    return 1 / float(h.iloc[-1])


def plan_import(body):
    """Work out what an import would do. Nothing is written."""
    d, platform, mode = IMPORTS.get(body.get("id")), str(body.get("platform") or "").strip()[:40], body.get("mode")
    chosen, decisions = body.get("symbols"), body.get("decisions")
    if not d or not d["entries"]:
        raise HTTPException(404, "Choose the file again.")
    if not platform:
        raise HTTPException(400, "Write the name of the bank or broker.")
    if mode not in ("add", "replace") or not isinstance(chosen, dict):
        raise HTTPException(400, "Choose what to do with the positions already there.")
    decisions = decisions if isinstance(decisions, dict) else {}
    chosen = {k: sym(v) if v else None for k, v in chosen.items()}
    ready, notes = [], Counter()
    for i, e in enumerate(d["entries"]):
        k = importer.key(e)
        if k not in chosen:
            notes["left out by you"] += 1
            continue
        try:
            euro = e["amount"] * euro_on(e["currency"], e["date"] or date.today())
            now = (e["price"] or 0) * euro_on(e["currency"], date.today()) if e["side"] == "hold" and not chosen[k] else 0
        except Exception:
            raise HTTPException(502, f"No exchange rate was found for {e['currency']}. Try again in a minute. Nothing was changed.")
        s = chosen[k] or e["isin"] or re.sub(r"[^A-Z0-9]", "", e["name"].upper())[:20]
        if not SYMBOL.match(s):
            raise HTTPException(400, f"Write a symbol for {e['name']}. Nothing was changed.")
        ready.append((i, e, s, not chosen[k], euro, now))
    if not ready:
        raise HTTPException(400, "Nothing is selected.")
    if mode == "add" and d["kind"] == "operations":  # a position typed by hand would be counted twice
        typed = {r[0] for r in sql("select symbol from positions where platform=? and symbol not in (select symbol from trades where platform=?)", [platform, platform])}
        if twice := sorted({r[2] for r in ready} & typed):
            raise HTTPException(400, f"{', '.join(twice[:5])} already in {platform}, entered without purchases. Adding them again would count them twice: choose Replace everything of this broker, or untick them.")
    held = sql("select symbol, name, quantity, cost_eur, manual_price_eur, manual_date from positions where platform=? order by symbol", [platform])
    saved = sql("select id, symbol, date, side, quantity, amount, currency, amount_eur, ref, account, at_time from trades where platform=? order by id", [platform])
    stamp = hashlib.sha1(repr((held, saved)).encode()).hexdigest()  # changes if the portfolio changes after the preview
    before = {r[0]: {"name": r[1], "qty": r[2], "cost": r[3], "manual": r[4], "date": r[5], "fresh": False} for r in held}
    after = {} if mode == "replace" else {s: dict(p) for s, p in before.items()}

    # Pair the operations of the file with the saved ones, best pairs first. Each saved operation is used once.
    old = {}
    for number, s, day, side, qty, amount, currency, euro, ref, account, at in ([] if mode == "replace" else saved):
        old.setdefault((s, str(day), side, round(qty, 6)), []).append(
            {"id": number, "amount": amount or 0, "currency": currency, "euro": euro or 0, "ref": ref or "", "account": account or "", "time": at or ""})
    pairs = []
    for i, e, s, _, euro, _ in ready:
        for o in old.get((s, str(e["date"]), e["side"], round(e["quantity"], 6)), []) if e["side"] != "hold" else []:
            if found := importer.compare(e, euro, o):
                pairs.append((found[0], abs(euro - o["euro"]), i, o["id"], found, o))
    match, used = {}, set()
    for _, _, i, number, found, o in sorted(pairs, key=lambda x: x[:4]):
        if i not in match and number not in used:
            match[i] = (found, o)
            used.add(number)

    trades, fill, isins, matches, totals, touched = [], [], {}, [], {}, set()
    for i, e, s, priceless, euro, now in ready:
        if e["isin"] and not priceless:
            isins[e["isin"]] = s
        name, qty = (after.get(s) or before.get(s) or {}).get("name") or e["name"][:80], e["quantity"]
        price = euro / qty
        touched.add(s)
        if e["side"] == "hold":
            q0, c0 = totals.get(s, (0, 0))
            totals[s] = (q0 + qty, c0 + euro)
            after[s] = {"name": name, "qty": q0 + qty, "cost": c0 + euro, "manual": (now or price) if priceless else None,
                        "date": date.today() if priceless else None, "fresh": True}
            notes["positions"] += 1
            continue
        if i in match:
            (_, state, suggest, reason), o = match[i]
            choice = decisions.get(str(i)) if decisions.get(str(i)) in ("keep", "skip") else suggest
            matches.append({"i": i, "state": state, "choice": choice, "reason": reason, "name": name, "symbol": s, "date": str(e["date"]), "side": e["side"], "quantity": qty,
                            "amount": e["amount"], "currency": e["currency"], "time": e["time"], "saved": {k: o[k] for k in ("amount", "currency", "time")}})
            if choice == "skip":
                notes["already there"] += 1
                fill.append((e["uid"], e["account"], e["time"], o["id"]))  # remember what the saved one did not say
                continue
        have = after.get(s)
        cost = euro
        if e["side"] == "buy":
            p = have or {"name": name, "qty": 0, "cost": 0, "manual": None, "date": None, "fresh": mode == "replace" or s in before}
            p["qty"], p["cost"] = p["qty"] + qty, p["cost"] + euro
            if priceless:
                p["manual"], p["date"] = price, e["date"]
            after[s] = p
        else:
            if not have or qty > have["qty"] * (1 + 1e-6) + 1e-6:
                notes["sales without their purchase"] += 1
                continue
            cost = have["cost"] * min(1, qty / have["qty"])
            if qty >= have["qty"] * (1 - 1e-6) - 1e-6:
                del after[s]
            else:
                have["qty"], have["cost"] = have["qty"] - qty, have["cost"] - cost
        trades.append([platform, s, name, e["date"], e["side"], qty, euro, cost, e["currency"], e["amount"], e["uid"], e["account"], e["time"]])
        notes["operations"] += 1
    if mode == "replace":
        touched |= set(before)
    result = [{"symbol": s, "name": (after.get(s) or before.get(s))["name"] if s in after or s in before else s,
               **{f"{k}_before": before.get(s, {}).get(k, 0) for k in ("qty", "cost")}, **{k: after.get(s, {}).get(k, 0) for k in ("qty", "cost")}} for s in sorted(touched)]
    return {"platform": platform, "mode": mode, "before": before, "after": after, "touched": touched, "trades": trades, "fill": fill, "isins": isins,
            "notes": dict(notes), "matches": matches, "result": result, "stamp": stamp}


@app.post("/api/import/preview")
def preview_import(body: dict = Body()):
    """What the portfolio would hold after the import, and which operations look already saved."""
    p = plan_import(body)
    return {k: p[k] for k in ("notes", "matches", "result", "stamp")}


def write_import(p):
    platform, before, after = p["platform"], p["before"], p["after"]
    if p["mode"] == "replace":
        sql("delete from trades where platform=?", [platform])
    for s in p["touched"]:
        new = after.get(s)
        if not new:
            sql("delete from positions where platform=? and symbol=?", [platform, s])
        elif s not in before:
            sql(ADD, [platform, s, new["name"], new["qty"], new["cost"], new["manual"], new["date"]])
        else:  # updated in place: the database cannot delete and add the same line in one transaction
            forget = ", turbo_symbol=null, turbo_side=null, turbo_ratio=null, turbo_start=null" if new["fresh"] else ""
            sql(f"update positions set name=?, quantity=?, cost_eur=?, manual_price_eur=?, manual_date=?{forget} where platform=? and symbol=?",
                [new["name"], new["qty"], new["cost"], new["manual"], new["date"], platform, s])
    for uid, account, at, number in p["fill"]:
        sql("update trades set ref=coalesce(nullif(ref, ''), ?), account=coalesce(nullif(account, ''), ?), at_time=coalesce(nullif(at_time, ''), ?) where id=?", [uid, account, at, number])
    for row in p["trades"]:
        sql("insert into trades(platform, symbol, name, date, side, quantity, amount_eur, cost_eur, currency, amount, ref, account, at_time) values(?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
    for isin, s in p["isins"].items():
        sql("insert or replace into isins values(?,?)", [isin, s])


@app.post("/api/import/apply")
def apply_import(body: dict = Body()):
    with db_lock:  # the portfolio must not move between the plan and the writing
        p = plan_import(body)
        if body.get("stamp") not in (None, p["stamp"]):
            raise HTTPException(409, "The portfolio changed after the preview. Check the result again.")
        back_up()
        put_setting("example", "")
        with atomic():
            write_import(p)
    IMPORTS.pop(body.get("id"), None)
    return {"ok": True, "notes": p["notes"]}


@app.post("/api/position")
def position(body: dict = Body()):
    put_setting("example", "")
    platform = str(body.get("platform", "")).strip()[:40]
    s = sym(body.get("symbol"))
    if not platform:
        raise HTTPException(400, "Choose the platform.")
    if body.get("remove"):
        sql("delete from positions where platform=? and symbol=?", [platform, s])
        sql("delete from holding_since where platform=? and symbol=?", [platform, s])
        return {"ok": True}
    try:
        qty, cost = float(body["quantity"]), float(body["cost"])
        manual = float(body["manual"]) if body.get("manual") not in (None, "") else None
        if not all(math.isfinite(x) for x in (qty, cost, manual or 0)) or qty <= 0 or cost < 0 or (manual or 0) < 0:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Quantity and total cost must be numbers, and quantity must be above zero.")
    name = str(body.get("name") or "").strip()[:80]
    if manual is None:
        try:
            name = name or quote(s)["name"]
        except Exception:
            raise HTTPException(404, f"{s} has no price on Yahoo Finance. Fill in the manual price to add it anyway.")
    turbo = [None, None, None, None]
    if manual is not None and body.get("under"):
        under, side, ratio = sym(body["under"]), body.get("side"), body.get("ratio")
        if side not in (1, -1) or not isinstance(ratio, (int, float)) or not 0 < ratio <= 100:
            raise HTTPException(400, "For a turbo choose long or short and write the ratio, for example 0.01 for the Nasdaq or 0.1 for a share.")
        old = sql("select manual_price_eur, turbo_symbol, turbo_start from positions where platform=? and symbol=?", [platform, s])
        if old and old[0][0] == manual and old[0][1] == under and old[0][2]:
            start = old[0][2]  # same typed price: keep the original starting point
        else:
            try:
                start = quote(under)["price"]
            except Exception:
                raise HTTPException(404, f"No price found for {under}, so the turbo cannot follow it.")
        turbo = [under, side, ratio, start]
    sql("insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)",
        [platform, s, name or s, qty, cost, manual, date.today() if manual is not None else None, *turbo])
    return {"ok": True}


@app.post("/api/holding")
def holding(body: dict = Body()):
    """Add, change or delete cash and other holdings that have no market price."""
    put_setting("example", "")
    number = body.get("id")
    old = None
    if number not in (None, "") and not (old := sql("select kind, cost_eur, amount, currency from holdings where id=?", [number := int(number)])):
        raise HTTPException(404, "This holding no longer exists.")
    if body.get("remove"):
        sql("delete from holdings where id=?", [number])
        return {"ok": True}
    platform, kind = str(body.get("platform") or "").strip()[:40], body.get("kind")
    currency = str(body.get("currency") or "EUR").upper()
    if not platform:
        raise HTTPException(400, "Write the bank, broker or place where it is held.")
    if kind not in HOLDING_KINDS or currency not in CURRENCIES:
        raise HTTPException(400, "Choose the type and the currency.")
    try:
        amount = float(body["amount"])
        cost = None if body.get("cost") in (None, "") else float(body["cost"])
        if not (-1e12 if kind in SIGNED else 0) <= amount < 1e12 or (cost is not None and not 0 <= cost < 1e12):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Write the value as a number. Only Other and Closed gain or loss can be below zero.")
    if kind == "closed":
        cost = old[0][1] if old and (old[0][0], old[0][2], old[0][3]) == (kind, amount, currency) else None
    elif cost is None and old and kind not in BALANCES and old[0][0] not in BALANCES:
        cost = old[0][1]  # left empty while editing: what was paid does not change
    if cost is None and amount < 0 and kind == "other":
        cost = 0.0  # something that now costs money to close: the whole of it is a loss
    elif cost is None or kind in BALANCES:  # money on an account: what was put in is what is there
        try:
            cost = amount * eur_rate(currency, date.today())
        except Exception:
            raise HTTPException(502, f"No exchange rate was found for {currency}. Try again in a minute.")
    name = str(body.get("name") or "").strip()[:80] or HOLDING_KINDS[kind]
    values = [platform, name, kind, currency, amount, cost, date.today()]
    if number in (None, ""):
        sql("insert into holdings(platform, name, kind, currency, amount, cost_eur, updated) values(?,?,?,?,?,?,?)", values)
    else:
        sql("update holdings set platform=?, name=?, kind=?, currency=?, amount=?, cost_eur=?, updated=? where id=?", values + [number])
    return {"ok": True}


def eur_rate(currency, day):
    """Euro for one unit of a currency on a given day."""
    if currency == "EUR":
        return 1.0
    if day >= date.today():
        return fx_to_eur(currency, {f"EUR{currency}=X": quote(f"EUR{currency}=X")})
    h = yf.Ticker(f"EUR{currency}=X").history(start=str(day - timedelta(days=7)), end=str(day + timedelta(days=1)))["Close"].dropna()
    return 1 / float(h.iloc[-1])


def price_on(s, day):
    """(price, currency) of a listing on a day: live if today, the closing price otherwise."""
    q = quote(s)
    if day >= date.today():
        return q["price"], q["currency"]
    h = yf.Ticker(s).history(start=str(day - timedelta(days=7)), end=str(day + timedelta(days=1)), auto_adjust=False)["Close"].dropna()
    return float(h.iloc[-1]) * (0.01 if yf_currency(s) == "GBp" else 1), q["currency"]


CURRENCIES = {"EUR", "USD", "GBP", "CHF", "JPY", "CAD", "AUD", "HKD", "SEK", "NOK", "DKK", "PLN"}


@app.post("/api/trade")
def add_trade(body: dict = Body()):
    """A purchase adds to a position, a sale takes its share of the cost away."""
    put_setting("example", "")
    platform, s, side = str(body.get("platform", "")).strip()[:40], sym(body.get("symbol")), body.get("side")
    if not platform:
        raise HTTPException(400, "Write the platform or broker, for example Directa.")
    try:
        qty, day = float(body["quantity"]), date.fromisoformat(body.get("date") or str(date.today()))
        amount = None if body.get("amount") in (None, "") else float(body["amount"])
        if side not in ("buy", "sell") or not 0 < qty < 1e12 or (amount is not None and not 0 <= amount < 1e12):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Quantity and price must be numbers above zero.")
    if day > date.today():
        raise HTTPException(400, "The date is in the future.")
    held = sql("select name, quantity, cost_eur, manual_price_eur from positions where platform=? and symbol=?", [platform, s])
    if side == "sell" and (not held or qty > held[0][1] * (1 + 1e-9)):
        raise HTTPException(400, f"You have {held[0][1]:g} of {s} on {platform}, so you cannot sell {qty:g}." if held else f"There is no {s} on {platform} to sell.")
    try:
        q = quote(s)
    except Exception:
        q = None
        if not held:
            raise HTTPException(404, f"{s} has no price on Yahoo Finance. Choose the company from the list, or use the form for certificates below.")
    currency = str(body.get("currency") or "EUR").upper()
    try:
        if amount is None:  # nothing typed: use the market price of that day
            if not q:
                raise HTTPException(400, "Write the price: there is no market price for this one.")
            unit, currency = price_on(s, day)
            amount = unit * qty
        elif body.get("per") == "share":
            amount *= qty
        if currency not in CURRENCIES and not (q and currency == q["currency"]):
            raise HTTPException(400, "Unknown currency.")
        euro = amount * eur_rate(currency, day)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "No price or exchange rate found for that day. Write the total paid in euro.")
    name = str(body.get("name") or "").strip()[:80] or (held[0][0] if held else quote_name(s) or q["name"])
    if side == "buy":
        cost = euro
        if held:
            sql("update positions set quantity=quantity+?, cost_eur=cost_eur+? where platform=? and symbol=?", [qty, cost, platform, s])
        else:
            sql("insert into positions(platform, symbol, name, quantity, cost_eur) values(?,?,?,?,?)", [platform, s, name, qty, cost])
    else:
        cost = held[0][2] * min(1, qty / held[0][1])
        if qty >= held[0][1] * (1 - 1e-9):
            sql("delete from positions where platform=? and symbol=?", [platform, s])
        else:
            sql("update positions set quantity=quantity-?, cost_eur=cost_eur-? where platform=? and symbol=?", [qty, cost, platform, s])
    sql("insert into trades(platform, symbol, name, date, side, quantity, amount_eur, cost_eur, currency, amount) values(?,?,?,?,?,?,?,?,?,?)", [platform, s, name, day, side, qty, euro, cost, currency, amount])
    return {"ok": True, "euro": euro, "unit": amount / qty, "currency": currency, "gain": euro - cost if side == "sell" else None}


@app.get("/api/trades")
def list_trades():
    keys = ("id", "platform", "symbol", "name", "date", "side", "quantity", "euro", "cost", "currency", "amount")
    rows = [dict(zip(keys, map(clean, r))) for r in sql("select id, platform, symbol, name, date, side, quantity, amount_eur, cost_eur, currency, amount from trades order by date desc, id desc limit 300")]
    last = sql("select max(saved) from backups")[0][0]
    return {"rows": rows, "realised": sql("select sum(amount_eur-cost_eur) from trades where side='sell'")[0][0] or 0, "backup": last}


@app.get("/api/breakeven")
def breakeven(symbols: str):
    """Where each share held gets back what it cost in euro, at today's exchange rate, and the dated trades."""
    out = {}
    for s in [x for x in dict.fromkeys(symbols.upper().split(",")) if SYMBOL.match(x)][:12]:
        # A price typed by hand is not a market price, so it has no line to draw on one.
        qty, cost = sql("select sum(quantity), sum(cost_eur) from positions where symbol=? and manual_price_eur is null", [s])[0]
        if not qty or qty <= 0 or not cost or cost <= 0:
            continue
        try:
            currency = quote(s)["currency"]
            rate = eur_rate(currency, date.today())
        except Exception:
            continue
        out[s] = {"price": cost / qty / rate, "currency": currency,
                  "trades": [[str(day), side] for day, side in sql("select date, side from trades where symbol=? order by date, id", [s])]}
    return out


@app.post("/api/trade/undo/{number}")
def undo_trade(number: int):
    """Delete an entry and take its effect out of the position."""
    put_setting("example", "")
    found = sql("select platform, symbol, name, side, quantity, cost_eur from trades where id=?", [number])
    if not found:
        raise HTTPException(404, "This entry no longer exists.")
    platform, s, name, side, qty, cost = found[0]
    held = sql("select quantity, cost_eur from positions where platform=? and symbol=?", [platform, s])
    if side == "buy":
        if not held or held[0][0] < qty * (1 - 1e-9):
            raise HTTPException(400, "Part of this purchase was sold later. Delete that sale first.")
        if held[0][0] <= qty * (1 + 1e-9):
            sql("delete from positions where platform=? and symbol=?", [platform, s])
        else:
            sql("update positions set quantity=quantity-?, cost_eur=greatest(0, cost_eur-?) where platform=? and symbol=?", [qty, cost, platform, s])
    elif held:
        sql("update positions set quantity=quantity+?, cost_eur=cost_eur+? where platform=? and symbol=?", [qty, cost, platform, s])
    else:
        sql("insert into positions(platform, symbol, name, quantity, cost_eur) values(?,?,?,?,?)", [platform, s, name, qty, cost])
    sql("delete from trades where id=?", [number])
    return {"ok": True}


SAVED = {"positions": "platform, symbol, name, quantity, cost_eur, manual_price_eur, manual_date, turbo_symbol, turbo_side, turbo_ratio, turbo_start",
         "trades": "id, platform, symbol, name, date, side, quantity, amount_eur, cost_eur, currency, amount, ref, account, at_time", "watchlist": "symbol, name, pos",
         "holding_since": "platform, symbol, since", "holdings": "id, platform, name, kind, currency, amount, cost_eur, updated"}


def back_up(full=False):
    data = {t: [[clean(v) for v in r] for r in sql(f"select {c} from {t}")] for t, c in SAVED.items()}
    if full:
        snapshot = export_portfolio()
        # Refuse to replace a portfolio that cannot be read back by this version.
        # A legacy row or invalid saved preference must not produce an unusable safety copy.
        try:
            read_export(snapshot)
        except HTTPException as e:
            raise HTTPException(400, "The current data cannot be saved as a complete restorable copy. Nothing was changed.") from e
        data["__export__"] = snapshot
    sql("insert or replace into backups values(?,?)", [time.time(), json.dumps(data)])
    sql("delete from backups where saved not in (select saved from backups order by saved desc limit 10)")


@app.post("/api/portfolio/reset")
def reset_portfolio(body: dict = Body()):
    """Empty the portfolio. A copy is kept, so it can come back."""
    if body.get("confirm") is not True:
        raise HTTPException(400, "Confirm first.")
    back_up()
    put_setting("example", "")
    sql("delete from positions")
    sql("delete from trades")
    sql("delete from holding_since")
    sql("delete from holdings")
    sql("delete from visits")
    if body.get("watchlist"):
        sql("delete from watchlist")
    put_setting("own", "1")  # the starting list of this folder no longer applies
    return {"ok": True}


@app.post("/api/portfolio/restore")
def restore_portfolio():
    """Swap the present portfolio with the last saved copy."""
    with db_lock:
        row = sql("select saved, data from backups order by saved desc limit 1")
        if not row:
            raise HTTPException(404, "There is no saved copy.")
        saved, data = row[0][0], json.loads(row[0][1])
        if "__export__" in data:
            # Imports save a complete snapshot. Swapping it also saves the current complete state.
            tables, preferences, drawings = read_export(data["__export__"])
            replace_export(tables, preferences, drawings, exact_preferences=True, remove_backup=saved)
            return {"ok": True}
        # Older portfolio-only backups remain readable, preserving their original behavior.
        put_setting("example", "")
        back_up()
        for t, columns in SAVED.items():
            if t not in data:
                continue
            sql(f"delete from {t}")
            for r in data[t]:
                sql(f"insert into {t}({', '.join(columns.split(', ')[:len(r)])}) values({','.join('?' * len(r))})", r)
        sql("delete from backups where saved=?", [saved])
    return {"ok": True}


# ---------------------------------------------------------------- export

# Everything the owner put in, or changed by hand, as described in EXPORT.md. Caches can be downloaded again,
# and the e-mail for the SEC and the phone address belong to this computer: none of them is exported.
EXPORT_VERSION = 1
EXPORTED = {**SAVED, "alerts": "id, symbol, name, kind, level, note, fired, fired_price, seen", "isins": "isin, symbol"}


@app.get("/api/export")
def export_portfolio():
    """The user's own data in a form that does not depend on the database. Never an example."""
    with db_lock:  # all the tables as they are at the same moment
        data = {t: [dict(zip(c.split(", "), map(clean, r))) for r in sql(f"select {c} from {t}")] for t, c in EXPORTED.items()}
        preferences = ui_settings()
        drawings = {key[len(DRAWINGS):]: json.loads(value) for key, value in sql("select key, value from settings where key like ?", [DRAWINGS + "%"])}
    return {"format": "desk-terminal-export", "version": EXPORT_VERSION, "app_version": STARTED,
            "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"), "data": data, "preferences": preferences, "drawings": drawings}


# What each field of an export file must hold, and the fields a row cannot do without.
NUMBERS = {"id", "quantity", "cost_eur", "manual_price_eur", "turbo_side", "turbo_ratio", "turbo_start", "amount_eur", "amount",
           "pos", "level", "fired", "fired_price"}
DATES = {"manual_date", "date", "since", "updated"}
NEEDED = {"positions": ("platform", "symbol", "quantity"), "trades": ("platform", "symbol", "date", "side", "quantity"),
          "watchlist": ("symbol",), "holding_since": ("platform", "symbol", "since"),
          "holdings": ("platform", "name", "kind", "currency", "amount"), "alerts": ("symbol", "kind", "level"),
          "isins": ("isin", "symbol")}
UNIQUE = {"positions": ("platform", "symbol"), "watchlist": ("symbol",), "holding_since": ("platform", "symbol"), "isins": ("isin",)}


def read_export(body):
    """The rows of an export file, all checked before anything is written."""
    bad = HTTPException(400, "This is not a complete Desk Terminal export file. Nothing was changed.")
    if not isinstance(body, dict) or body.get("format") != "desk-terminal-export":
        raise HTTPException(400, "This is not a Desk Terminal export file.")
    version, data, preferences = body.get("version"), body.get("data"), body.get("preferences", {})
    if type(version) is not int or version < 1:
        raise bad
    if version != EXPORT_VERSION:
        raise HTTPException(400, "This file comes from a newer Desk Terminal. Update this one first.")
    if not isinstance(data, dict) or not isinstance(preferences, dict):
        raise bad
    try:
        if len(json.dumps(preferences, allow_nan=False)) > 30000:
            raise bad
    except (ValueError, TypeError):
        raise bad
    tables = {}
    for table, listed in EXPORTED.items():
        columns, rows, seen = listed.split(", "), data.get(table), set()
        if not isinstance(rows, list):
            raise bad
        if "id" in columns and all(isinstance(r, dict) and type(r.get("id")) is int for r in rows):
            rows = sorted(rows, key=lambda r: r["id"])  # keeps the order of the entries
        columns = [c for c in columns if c != "id"]  # new numbers are given here, so later entries never repeat one
        tables[table] = (columns, [])
        for row in rows:
            if not isinstance(row, dict) or any(row.get(c) in (None, "") for c in NEEDED[table]):
                raise bad
            for c in columns:
                v = row.get(c)
                if v is None:
                    continue
                if c in NUMBERS:
                    if type(v) not in (int, float) or abs(v) > 1e15 or not math.isfinite(v):
                        raise bad
                elif c == "seen":
                    if not isinstance(v, bool):
                        raise bad
                elif not isinstance(v, str) or len(v) > 300:
                    raise bad
                elif c in DATES:
                    try:
                        date.fromisoformat(v)
                    except ValueError:
                        raise bad
            if table in ("positions", "trades") and not 0 < row["quantity"] < 1e12:
                raise bad
            if table == "trades" and row["side"] not in ("buy", "sell"):
                raise bad
            if table == "holdings" and (row["kind"] not in HOLDING_KINDS or row["currency"] not in CURRENCIES
                                        or (row["kind"] not in SIGNED and row["amount"] < 0)):
                raise bad
            if table == "alerts" and (row["kind"] not in ("above", "below", "move") or row["level"] < 0):
                raise bad
            if table in UNIQUE:
                key = tuple(row[c] for c in UNIQUE[table])
                if key in seen:
                    raise bad
                seen.add(key)
            tables[table][1].append([row.get(c) for c in columns])
    return tables, preferences, read_drawings(body, bad)


def read_drawings(body, bad):
    """The drawings of an export file for each settings row, or None for a file made before there were any."""
    if "drawings" not in body:
        return None
    listed = body["drawings"]
    if not isinstance(listed, dict) or len(listed) > 2000:
        raise bad
    drawings = {}
    try:
        for symbol, shapes in listed.items():
            key = drawings_key(symbol)
            if key in drawings or not isinstance(shapes, list) or len(shapes) > 100:
                raise bad
            drawings[key] = json.dumps([drawing(x) for x in shapes], allow_nan=False)
    except (KeyError, TypeError, ValueError, OverflowError):
        raise bad
    return drawings


def replace_export(tables, preferences, drawings=None, exact_preferences=False, remove_backup=None):
    """Replace one complete snapshot, transactionally on both DuckDB and SQLite."""
    with db_lock:
        try:
            merged = json.dumps(preferences if exact_preferences else {**ui_settings(), **preferences}, allow_nan=False)
        except (ValueError, TypeError) as e:
            raise HTTPException(400, "Invalid settings. Nothing was changed.") from e
        if len(merged) > 30000:
            raise HTTPException(400, "Too many settings in this file. Nothing was changed.")
        with atomic():
            back_up(full=True)
            put_setting("example", "")
            for table, (columns, rows) in tables.items():
                values = f"({', '.join(columns)}) values({','.join('?' * len(columns))})"
                if table in UNIQUE:
                    # Do not delete and insert the same primary key within a DuckDB transaction.
                    keys = UNIQUE[table]
                    old = set(sql(f"select {', '.join(keys)} from {table}"))
                    keep = set()
                    for row in rows:
                        keep.add(tuple(row[columns.index(key)] for key in keys))
                        sql(f"insert or replace into {table}{values}", row)
                    for key in old - keep:
                        sql(f"delete from {table} where " + " and ".join(f"{c}=?" for c in keys), list(key))
                else:
                    sql(f"delete from {table}")
                    for row in rows:
                        sql(f"insert into {table}{values}", row)
            sql("delete from visits")
            put_setting("own", "1")
            put_setting("ui", merged)
            if drawings is not None:  # an older file has none: the present ones stay
                old = {key for key, in sql("select key from settings where key like ?", [DRAWINGS + "%"])}
                for key, value in drawings.items():
                    put_setting(key, value)
                for key in old - set(drawings):
                    sql("delete from settings where key=?", [key])
            if remove_backup is not None:
                sql("delete from backups where saved=?", [remove_backup])
            refreshed = alert_rows("where fired is not null and not seen")
        # Publish freshly generated alert ids only after the transaction commits.
        RINGING[:] = refreshed
    return {"positions": len(tables["positions"][1]), "holdings": len(tables["holdings"][1])}


@app.post("/api/export/restore")
def import_export_file(body: dict = Body()):
    """Restore a complete export only after validation; retain a complete safety copy."""
    return replace_export(*read_export(body))


# ---------------------------------------------------------------- look inside the funds

def fund_data(s, name):
    """Holdings of a fund, refreshed daily and kept on disk in case the issuer does not answer."""
    row = sql("select saved, data from funds where symbol=?", [s])
    if row and time.time() - row[0][0] < 20 * 3600:
        return json.loads(row[0][1])
    try:
        d = cached(("fund", s), 600, lambda: read_fund(s, name), stale=False)
        sql("insert or replace into funds values(?,?,?)", [s, time.time(), json.dumps(d)])
        return d
    except Exception as e:
        print(f"[fund] {s}: {type(e).__name__}: {e}", flush=True)
        return json.loads(row[0][1]) if row else None


def read_fund(s, name):
    """The issuer's full list when it is known, otherwise Yahoo's ten largest."""
    ref = xray.fund_ref(s, name) or xray.fund_ref(s, quote_name(s))
    if ref:
        try:
            return xray.fund(s, ref)
        except Exception as e:
            print(f"[fund] {s}: {type(e).__name__}: {e}", flush=True)
            if s in xray.FUNDS:
                raise
    return xray.fund(s)


def quote_name(s):
    try:
        return next((q.get("longname") or "" for q in yf.Search(s, max_results=3, news_count=0).quotes if q["symbol"] == s), "")
    except Exception:
        return ""


def classify(name, symbol=None):
    """(sector, country) of one company, remembered once found."""
    hit = xray.KNOWN.get(symbol) or xray.KNOWN.get(xray.key(name))
    if hit:
        return hit[0], hit[1]

    def run():
        sector, country = None, None
        try:
            sector = xray.look_up(name, symbol)[0]
            if symbol:
                country = profile(symbol).get("hq_country")
        except Exception:
            pass
        return sector, country
    return cached(("class", symbol or xray.key(name)), 86400, run)


def is_fund(s):
    def run():
        return next((q.get("quoteType") in ("ETF", "MUTUALFUND") for q in yf.Search(s, max_results=3, news_count=0).quotes if q["symbol"] == s), False)
    try:
        return cached(("isfund", s), 86400, run)
    except Exception:
        return False


@app.get("/api/xray")
def look_through(platform: str = ""):
    everything = portfolio()["rows"]
    platforms = list(dict.fromkeys(r["platform"] for r in everything))
    rows = [r for r in everything if r["value"] and (not platform or r["platform"] == platform)]
    names = {r["symbol"]: r["name"] for r in rows if not r["manual"]}
    assets = {s: a for s, n in names.items() if (a := xray.asset(s, n))}
    maybe = [s for s in names if s not in assets and s not in xray.KNOWN and not s.endswith(("-EUR", "-USD"))]
    inside = {s for s, yes in zip(maybe, pool.map(lambda s: s in xray.FUNDS or is_fund(s), maybe)) if yes}
    funds = {s: d for s, d in zip(inside, pool.map(lambda s: fund_data(s, names[s]), list(inside))) if d}
    items, isins, cards, missing = {}, {}, {}, []

    def add(k, name, value, kind, sector, country, via, symbol=None):
        x = items.setdefault(k, {"name": name, "value": 0.0, "kind": kind, "sector": sector, "country": country, "symbol": None, "via": {}})
        x["value"] += value
        x["via"][via] = x["via"].get(via, 0.0) + value
        x["symbol"], x["sector"], x["country"] = x["symbol"] or symbol, x["sector"] or sector, x["country"] or country

    for r in sorted(rows, key=lambda r: r["symbol"] in inside):  # direct holdings first, so their names win
        s, v = r["symbol"], r["value"]
        if r.get("kind"):
            add(s, r["name"], v, r["label"], r["label"], "No country", r["name"])
        elif s in assets:
            name, group = assets[s]
            add(name, name, v, group, group, "No country", r["name"])
        elif s in inside:
            d = funds.get(s)
            if not d:
                missing.append(r["name"])
                add(s, r["name"], v, "Not broken down", "Unknown", "Unknown", r["name"])
                continue
            others = dict(d.get("sectors") or {})
            for h in d["rows"]:
                k = isins.setdefault(h["isin"], h["key"]) if h["isin"] else h["key"]
                k = k if k in items else h["key"]
                sector, country = (h["sector"], h["country"]) if h["sector"] else classify(h["name"], h.get("symbol"))
                add(k, h["name"], v * h["weight"] / 100, "Shares through funds", sector, h["country"] or country, r["name"])
                if sector in others:
                    others[sector] = max(0, others[sector] - h["weight"])
            rest = 1 - sum(h["weight"] for h in d["rows"]) / 100
            if "sectors" in d:  # only the ten largest are known: the others stay together, split by sector
                left = sum(others.values())
                for sector, weight in (others if left else {"Unknown": 1}).items():
                    if weight:
                        add((s, sector), f"{r['name']}, other {sector.lower()} holdings", v * rest * weight / (left or 1), "Not broken down", sector, "Unknown", r["name"])
            elif rest > 0.0005:
                add("rest", "Cash and other items inside funds", v * rest, "Cash and other in funds", "Cash and other", "No country", r["name"])
            card = cards.setdefault(s, {"symbol": s, "name": r["name"], "issuer": d["issuer"], "date": d["date"], "count": d["count"], "value": 0.0,
                                        "top": [[h["name"], h["weight"]] for h in sorted(d["rows"], key=lambda h: -h["weight"])[:10]]})
            card["value"] += v
        elif r["manual"]:
            add(s, r["name"], v, "Certificates", "Certificates", "No country", r["name"])
        elif s.endswith(("-EUR", "-USD")):
            add(s, r["name"], v, "Crypto", "Crypto", "No country", r["name"])
        else:
            sector, country = classify(r["name"], s)
            name = (xray.KNOWN.get(s) or [None, None, r["name"]])[2]
            add(xray.key(name), name, v, "Shares held directly", sector, country, "Held directly", s)
    total = sum(x["value"] for x in items.values())
    kinds, sectors, countries = {}, {}, {}
    for r in rows:
        s = r["symbol"]
        kind = r["label"] if r.get("kind") else assets[s][1] if s in assets else "Funds" if s in inside else "Certificates" if r["manual"] else "Crypto" if s.endswith(("-EUR", "-USD")) else "Single shares"
        kinds[kind] = kinds.get(kind, 0) + r["value"]
    for x in items.values():
        x["sector"], x["country"] = x["sector"] or "Unknown", x["country"] or "Unknown"
        sectors[x["sector"]] = sectors.get(x["sector"], 0) + x["value"]
        countries[x["country"]] = countries.get(x["country"], 0) + x["value"]
    order = lambda d: sorted(([k, v] for k, v in d.items()), key=lambda x: -x[1])
    return {"platforms": platforms, "total": total, "kinds": order(kinds), "sectors": order(sectors), "countries": order(countries), "missing": missing,
            "funds": sorted(cards.values(), key=lambda c: -c["value"]),
            "items": [{**x, "via": order(x["via"])} for x in sorted(items.values(), key=lambda x: -x["value"])]}


# ---------------------------------------------------------------- implied volatility

NEWYORK = ZoneInfo("America/New_York")
option_pool = ThreadPoolExecutor(4)  # few at a time, so prices keep flowing and Yahoo does not refuse
US_EXCHANGES = {"NYQ", "NMS", "NGM", "NCM", "ASE"}
GAUGES = [  # (symbol, name, what it covers, source)
    ("^VIX", "VIX", "US shares, S&P 500", "Cboe"), ("^VXN", "VXN", "Nasdaq 100", "Cboe"), ("V2TX", "VSTOXX", "Euro area, Euro Stoxx 50", "STOXX"),
    ("V1X", "VDAX-NEW", "Germany, DAX", "STOXX"), ("^GVZ", "GVZ", "Gold", "Cboe"), ("^OVX", "OVX", "Oil", "Cboe"),
    ("^MOVE", "MOVE", "US government bonds, own scale", "ICE"), ("^VVIX", "VVIX", "The VIX itself", "Cboe"), ("^SKEW", "SKEW", "Fear of a crash, 100 is calm", "Cboe"),
]
GAUGE_NAMES = {s: n for s, n, _, _ in GAUGES}
CURVE = [("^VIX9D", 9), ("^VIX", 30), ("^VIX3M", 91), ("^VIX6M", 182), ("^VIX1Y", 365)]
STOXX_FILE = "https://www.stoxx.com/document/Indices/Current/HistoricalData/h_{}.txt"


def gauge(s):
    """Five years of daily closes of a volatility index: [(day, value)]."""
    def run():
        if s.startswith("^"):
            h = yf.Ticker(s).history(period="5y", auto_adjust=False)["Close"].dropna()
            rows = [(str(d.date()), float(v)) for d, v in h.items()]
        else:  # STOXX publishes its own as a text file, once a day
            r = research.requests.get(STOXX_FILE.format(s.lower()), headers=research.UA, timeout=20)
            r.raise_for_status()
            rows = []
            for line in r.text.splitlines():
                m = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d{4});\w+;(\d+(?:\.\d+)?)", line.strip())
                if m:
                    rows.append((f"{m[3]}-{m[2]}-{m[1]}", float(m[4])))
            rows = rows[-1300:]
        if not rows:
            raise ValueError(f"No data for {s}")
        return rows
    return cached(("gauge", s), 600 if s.startswith("^") else 7200, run)


def last_year(rows):
    since_ = str(date.today() - timedelta(days=365))
    return [(d, v) for d, v in rows if d >= since_]


def option_dates(s):
    """The dates with options on a security, soonest first. Empty when Yahoo has none."""
    return cached(("optdates", s), 3600, lambda: list(yf.Ticker(s).options or []))


def option_source(s, name=None):
    """(symbol whose options describe this one, how): its own, the same company in New York, or what it follows."""
    def run():
        if option_dates(s):
            return s, "own"
        label = name or quote_name(s) or quote(s)["name"]
        other = volatility.follows(s, label, (xray.asset(s, label) or (None,))[0])
        if other:
            return other, "follows"
        if "." in s or ISIN_CODE.match(s):
            for q in yf.Search(tickers.nickname(label), max_results=12, news_count=0).quotes:
                same = xray.key(q.get("longname") or q.get("shortname") or "") == xray.key(label)
                if same and q.get("quoteType") == "EQUITY" and q.get("exchange") in US_EXCHANGES and option_dates(q["symbol"]):
                    return q["symbol"], "us"
        return None, None
    return cached(("optsource", s), 43200, run)


ISIN_CODE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]")


def read_options(s, whole=False):
    """Implied volatility of a security that has options: the dates around 30 days, or a fuller set."""
    def run():
        now = time.time()
        end = {d: datetime.fromisoformat(d).replace(hour=16, tzinfo=NEWYORK).timestamp() for d in option_dates(s)}
        left = {round((t - now) / 86400, 3): d for d, t in end.items()}
        chosen = [left[x] for x in (volatility.pick_dates if whole else volatility.around)(list(left))]
        if not chosen:
            return None
        try:
            rate = max(0.0, quote("^IRX")["price"] / 100)
        except Exception:
            rate = 0.04
        ticker = yf.Ticker(s)
        ticker.options  # reads the list of dates once, before the dates themselves

        def one(d):
            c = ticker.option_chain(d)
            rows = lambda t: [{"strike": float(x["strike"]), "bid": clean(x["bid"]), "ask": clean(x["ask"]), "last": clean(x["lastPrice"]), "volume": clean(x["volume"]) or 0,
                               "traded": x["lastTradeDate"].timestamp() if not pd.isna(x["lastTradeDate"]) else None} for x in t.to_dict("records")]
            u = c.underlying or {}
            e = volatility.expiry(rows(c.calls), rows(c.puts), u.get("regularMarketPrice"), u.get("regularMarketTime") or now, end[d], rate)
            return u, e and {**e, "date": d}

        def safe(d):
            try:
                return one(d)
            except Exception:
                return {}, None
        # The short list may be read from inside option_pool, so it never waits for that pool.
        answers = list(option_pool.map(safe, chosen)) if whole else [safe(d) for d in chosen]
        if not any(u for u, _ in answers):
            raise ValueError(f"Yahoo did not send the options of {s}")  # not remembered, so the next request tries again
        terms = [e for _, e in answers if e]
        u = next((u for u, e in answers if e), {})
        vol = volatility.at_days(terms, 30)
        if not vol:
            return None
        results = [u.get(k) for k in ("earningsTimestampStart", "earningsTimestamp") if (u.get(k) or 0) > now]
        used = min(terms, key=lambda t: abs(t["days"] - 30))
        estimated = any(t["estimated"] for t in terms if abs(t["days"] - 30) < 31)
        out = {"symbol": s, "price": u["regularMarketPrice"], "currency": u.get("currency"), "time": u.get("regularMarketTime"), "terms": terms, "iv30": vol,
               "skew": volatility.at_days(terms, 30, "skew"), "smile_date": used["date"], "estimated": estimated,
               "results": str(datetime.fromtimestamp(min(results), NEWYORK).date()) if results else None, "results_estimated": bool(u.get("isEarningsDateEstimate"))}
        if not estimated and out["time"]:
            sql("insert or replace into iv_history values(?,?,?)", [s, datetime.fromtimestamp(out["time"], NEWYORK).date(), vol])
        return out
    full = _cache.get(("options", s, True))
    if not whole and full and full[1] and time.time() - full[0] < 900:
        return full[1]
    return cached(("options", s, whole), 900, run)


def past_volatility(s):
    """One year of implied volatility: from an index made for it, or from the days saved on this computer."""
    index = volatility.GAUGE_OF.get(s)
    if index:
        try:
            return index, [(d, v / 100) for d, v in last_year(gauge(index))]
        except Exception:
            pass
    return None, [(str(d), v) for d, v in sql("select date, iv30 from iv_history where symbol=? and date >= ? order by date", [s, date.today() - timedelta(days=365)])]


def year_closes(s):
    """About fourteen months of closes, enough for one year of 20-day volatility."""
    def run():
        h = yf.Ticker(s).history(period="2y", auto_adjust=True)["Close"].dropna()
        if h.empty:
            raise ValueError(f"No prices for {s}")
        return [(str(d.date()), float(v)) for d, v in h.items()][-300:]
    return cached(("closes", s), 1800, run)


def volatility_of(s, name=None, whole=False):
    source = how = read = None
    silent = False  # Yahoo did not answer, which is not the same as having no options
    try:
        source, how = option_source(s, name)
        read = read_options(source, whole) if source and option_dates(source) else None
    except Exception:
        silent = True
    past = volatility.realised(year_closes(s))
    index, history = past_volatility(source or s)
    now = read["iv30"] if read else history[-1][1] if index and history else None
    # The rank compares like with like: an index against its own past, never against our figure.
    place = volatility.standing([v for _, v in history], history[-1][1] if index and history else now)
    return {"symbol": s, "source": source, "how": how, "silent": silent, "index": index and GAUGE_NAMES.get(index, index.lstrip("^")), "iv30": now, "from_index": not read and now is not None,
            "move": volatility.move(now, 30) if now else None, "realised": past[-1][1] if past else None, "place": place, "least": volatility.LEAST_HISTORY,
            "options": read, "past": past, "history": history}


@app.get("/api/volatility")
def volatility_market():
    """The volatility indices of the markets, and what the VIX family expects further ahead."""
    def one(g):
        s, name, about, source = g
        try:
            rows = last_year(gauge(s))
        except Exception:
            return {"symbol": s, "name": name, "about": about, "source": source, "value": None}
        values = [v for _, v in rows]
        return {"symbol": s, "name": name, "about": about, "source": source, "value": values[-1], "date": rows[-1][0], "change": values[-1] - values[-2] if len(values) > 1 else None,
                "spark": values[-60:], **volatility.standing(values, values[-1])}

    def point(c):
        try:
            rows = gauge(c[0])
            return {"days": c[1], "now": rows[-1][1], "before": rows[-22][1] if len(rows) > 21 else None, "date": rows[-1][0]}
        except Exception:
            return None
    lines = {}
    for s in ("^VIX", "V2TX"):
        try:
            lines[GAUGE_NAMES[s]] = gauge(s)
        except Exception:
            pass
    return {"gauges": list(pool.map(one, GAUGES)), "curve": [x for x in pool.map(point, CURVE) if x], "lines": lines}


def volatility_rows():
    names = {s: n for s, n in followed().items() if (xray.asset(s, n) or ("", ""))[1] != "Money market"}

    def one(s):
        try:
            v = volatility_of(s, names[s])
        except Exception:
            return {"symbol": s, "name": names[s], "failed": True}
        o = v["options"] or {}
        return {**{k: v[k] for k in ("symbol", "source", "how", "silent", "index", "iv30", "from_index", "move", "realised", "place")}, "name": names[s],
                "skew": o.get("skew"), "results": o.get("results"), "results_estimated": o.get("results_estimated"), "estimated": o.get("estimated", False), "time": o.get("time")}
    return list(option_pool.map(one, list(names)[:80]))


@app.get("/api/volatility/mine")
def volatility_mine():
    key = ("ivmine", ",".join(sorted(followed())))
    rows = cached(key, 600, volatility_rows)
    if any(r.get("failed") or r.get("silent") for r in rows):
        _cache.pop(key, None)  # an incomplete answer is not remembered, so the next request tries again
    held = {}
    for r in portfolio()["rows"]:
        if r["value"] and not r["manual"]:
            held[r["symbol"]] = held.get(r["symbol"], 0) + r["value"]
    return {"rows": [{**r, "value": held.get(r["symbol"])} for r in rows], "least": volatility.LEAST_HISTORY}


@app.get("/api/volatility/{s}")
def volatility_one(s: str):
    s = sym(s)
    known = followed().get(s)
    try:
        out = volatility_of(s, known, whole=True)
    except Exception:
        raise HTTPException(404, f"No price history for {s}, so there is nothing to measure.")
    return {**out, "closes": year_closes(s)[-126:]}


def keep_volatility():
    """Once each New York trading day, saves the implied volatility of what the user follows, so that a history builds up."""
    time.sleep(120)
    while True:
        try:
            now = datetime.now(NEWYORK)
            if now.weekday() < 5 and (now.hour, now.minute) >= (10, 15) and setting("iv_day") != str(now.date()) and ui_settings().get("keepVol") is not False:
                volatility_rows()
                put_setting("iv_day", str(now.date()))
        except Exception as e:
            print(f"[volatility] {type(e).__name__}: {e}", flush=True)
        time.sleep(900)


# ---------------------------------------------------------------- alerts

RINGING = []
ALERT_KEYS = ("id", "symbol", "name", "kind", "level", "note", "fired", "fired_price", "seen")


def alert_rows(where=""):
    return [dict(zip(ALERT_KEYS, r)) for r in sql(f"select {', '.join(ALERT_KEYS)} from alerts {where} order by fired desc nulls first, id desc")]


def is_hit(a, price, pct):
    return price >= a["level"] if a["kind"] == "above" else price <= a["level"] if a["kind"] == "below" else abs(pct or 0) >= a["level"]


def fire(a, price):
    """Mark a waiting alert as rung, unless it has rung or been deleted meanwhile."""
    with db_lock:
        if not sql("select 1 from alerts where id=? and fired is null", [a["id"]]):
            return
        fired = time.time()
        sql("update alerts set fired=?, fired_price=? where id=?", [fired, price, a["id"]])
        RINGING.append({**a, "fired": fired, "fired_price": price})
    print(f"[alert] {a['name']}: {price}", flush=True)


def watch_alerts():
    """Runs as long as the black window is open, even with the browser closed."""
    followed = set()
    with db_lock:
        RINGING[:] = alert_rows("where fired is not null and not seen")
    while True:
        try:
            waiting = alert_rows("where fired is null")
            need = {a["symbol"] for a in waiting}
            if need != followed:
                hub.add(need - followed, need - followed)
                hub.drop(followed - need, followed - need)
                followed = need
            for a in waiting:
                t = hub.ticks.get(a["symbol"])
                if t and is_hit(a, t["price"], t["pct"]):
                    fire(a, t["price"])
        except Exception as e:
            print(f"[alert] {type(e).__name__}: {e}", flush=True)
        time.sleep(1)


@app.get("/api/alerts")
def list_alerts():
    rows = alert_rows()
    book = quotes([a["symbol"] for a in rows])
    return [{**a, "price": (book.get(a["symbol"]) or {}).get("price"), "currency": (book.get(a["symbol"]) or {}).get("currency")} for a in rows]


@app.post("/api/alert")
def add_alert(body: dict = Body()):
    s, kind, level = sym(body.get("symbol")), body.get("kind"), body.get("level")
    try:
        q = quote(s)
    except Exception:
        raise HTTPException(404, f"No price found for {s}.")
    note = ""
    if kind == "rule":
        try:
            ath = float(daily(s)["high"].max())
        except Exception:
            raise HTTPException(404, f"No price history for {s}, so its all-time high is unknown.")
        drop = rule_drop()
        kind, level, note = "below", ath * (1 - drop / 100), f"{drop:g}% below the all-time high"
    if kind not in ("above", "below", "move") or not isinstance(level, (int, float)) or not math.isfinite(level) or level <= 0:
        raise HTTPException(400, "Choose a condition and write a number above zero.")
    a = {"kind": kind, "level": level}
    if is_hit(a, q["price"], q["pct"]):
        raise HTTPException(400, f"{q['name']} is already there: it trades at {q['price']:.4g} {q['currency']}{', ' + note if note else ''}.")
    if sql("select 1 from alerts where symbol=? and kind=? and abs(level-?)<1e-9 and fired is null", [s, kind, level]):
        raise HTTPException(400, "This alert already exists.")
    names = dict(sql("select symbol, name from positions") + sql("select symbol, name from watchlist"))
    sql("insert into alerts(symbol, name, kind, level, note) values(?,?,?,?,?)", [s, names.get(s) or q["name"], kind, level, note])
    return {"ok": True}


@app.post("/api/alert/{action}/{number}")
def change_alert(action: str, number: int):
    if action == "delete":
        sql("delete from alerts where id=?", [number])
    elif action == "seen":
        sql("update alerts set seen=true where id=?", [number])
    else:
        raise HTTPException(404, "Unknown action.")
    RINGING[:] = [a for a in RINGING if a["id"] != number]
    return {"ok": True}


@app.post("/api/sql")
def run_sql(body: dict = Body()):
    q = str(body.get("query", "")).strip()
    try:
        with db_lock:
            parsed = db.extract_statements(q)
            if len(parsed) != 1 or parsed[0].type != duckdb.StatementType.SELECT:
                raise HTTPException(400, "Only one SELECT question at a time. Data cannot be changed from here.")
            cur = db.execute(q)
            cols, rows = [d[0] for d in cur.description], cur.fetchmany(500)
    except duckdb.Error as e:
        raise HTTPException(400, str(e)[:400])
    return {"cols": cols, "rows": [[x if isinstance(x, (int, float, str, bool, type(None))) and clean(x) is not None else (None if x is None else str(x)) for x in r] for r in rows]}


app.mount("/", StaticFiles(directory=HERE / "static", html=True))

def serve():
    hub.start()
    threading.Thread(target=watch_alerts, daemon=True).start()
    threading.Thread(target=keep_volatility, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    print(f"\nDesk Terminal is running at {URL}\nKeep this window open. Close it to stop the terminal.\n", flush=True)
    if os.environ.get("DESK_NO_BROWSER") != "1":
        threading.Timer(1.5, webbrowser.open, [URL]).start()
    serve()
