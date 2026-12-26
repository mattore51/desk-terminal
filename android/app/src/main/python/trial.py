"""Trial app: proves that Desk Terminal's price engine runs on the phone by itself.

A small local server, the same live price stream as the Windows app and a SQLite file.
The server and the page come up first, with the last saved prices. The data libraries,
which are slow to load on a phone, are loaded behind them.
"""
import importlib.metadata
import platform
import secrets
import socket
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DEFAULTS = ("BTC-USD", "ETH-USD", "AAPL", "SPY", "SWDA.MI", "EURUSD=X")
LIMIT = 30

token = secrets.token_urlsafe(16)
url = None
starting = threading.Lock()
db_lock = threading.Lock()
db = hub = None
names = {}
history = "waiting"
began = 0.0  # time.monotonic() when the app was opened
timings = {"Page ready": "...", "Price engine loaded": "...", "All first prices": "..."}


def mark(step):
    timings[step] = f"{time.monotonic() - began:.1f} s"


def saved_prices():
    return {row[0]: dict(zip(("name", "currency", "price", "pct", "time"), row[1:])) for row in sql("select * from last")}


def save_prices():
    for symbol in symbols():
        tick = hub.ticks.get(symbol)
        if tick:
            name, currency = names.get(symbol, ("", ""))
            sql("insert or replace into last values(?,?,?,?,?,?)", (symbol, name, currency, tick["price"], tick["pct"], tick["time"]))


def sql(query, args=()):
    with db_lock, db:
        return db.execute(query, args).fetchall()


def symbols():
    return [row[0] for row in sql("select symbol from watch order by rowid")]


def fetch_quote(symbol):
    """Last price from the daily candles, for symbols that the stream leaves silent."""
    import yfinance as yf
    t = yf.Ticker(symbol)
    closes = t.history(period="5d", interval="1d", auto_adjust=False)["Close"].dropna()
    meta = t.history_metadata
    price = float(meta.get("regularMarketPrice") or closes.iloc[-1])
    before = float(closes.iloc[-2]) if len(closes) > 1 else price
    scale = 0.01 if meta.get("currency") == "GBp" else 1
    at = meta.get("regularMarketTime")  # a number or a pandas Timestamp, depending on the call
    at = at.timestamp() if hasattr(at, "timestamp") else float(at or time.time())
    names[symbol] = (meta.get("shortName") or meta.get("longName") or "", "GBP" if scale != 1 else meta.get("currency") or "")
    return {"price": price * scale, "change": (price - before) * scale, "pct": (price / before - 1) * 100 if before else 0,
            "time": at}


def check_history():
    """Charts need the price history, so try to download one year."""
    global history
    import yfinance as yf
    try:
        rows = len(yf.Ticker("AAPL").history(period="1y"))
        history = f"OK ({rows} days)" if rows else "FAILED: no data"
    except Exception as e:
        history = f"FAILED: {type(e).__name__}: {e}"


def first_price(symbol):
    try:
        hub.put(symbol, {**fetch_quote(symbol), "session": "regular", "how": "poll"})
    except Exception as e:
        print(f"[trial] {symbol}: {type(e).__name__}", flush=True)


def load_engine(folder):
    """Load the data libraries, ask for all prices at once, then start the live stream."""
    global hub, history
    try:
        import yfinance as yf
        from live import Hub

        yf.set_tz_cache_location(str(Path(folder) / "yfinance"))
        engine = Hub(fetch_quote)
        current = symbols()
        engine.add(current, current)
        engine.polled = {symbol: (time.time(), time.time()) for symbol in current}  # asked below, not twice
        hub = engine
        mark("Price engine loaded")
        engine.start()
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(first_price, current))
        mark("All first prices")
    except Exception as e:
        history = f"FAILED: {type(e).__name__}: {e}"
        return
    threading.Thread(target=check_history, daemon=True).start()
    while True:
        save_prices()
        time.sleep(5)


def version(package):
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return "?"


def web_app():
    from starlette.applications import Starlette
    from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
    from starlette.routing import Route

    def allowed(request):
        return secrets.compare_digest(request.query_params.get("token", ""), token)

    def page(request):
        return FileResponse(Path(__file__).with_name("trial.html"))

    def state(request):
        if not allowed(request):
            return PlainTextResponse("Forbidden", 403)
        rows, saved = [], saved_prices()
        for symbol in symbols():
            old = saved.get(symbol, {})
            tick = (hub and hub.ticks.get(symbol)) or ({**old, "how": "saved"} if old else {})
            name, currency = names.get(symbol) or (old.get("name", ""), old.get("currency", ""))
            rows.append({"symbol": symbol, "name": name, "currency": currency,
                         **{k: tick.get(k) for k in ("price", "pct", "time", "how", "seq")}})
        checks = {**timings, "Price history": history, "Live updates received": hub.pushes if hub else 0,
                  "Python": platform.python_version(),
                  **{p: version(p) for p in ("yfinance", "pandas", "numpy", "curl_cffi")}}
        return JSONResponse({"rows": rows, "checks": checks, "now": time.time()})

    def change(request):
        if not allowed(request):
            return PlainTextResponse("Forbidden", 403)
        symbol = request.query_params.get("symbol", "").strip().upper()[:24]
        if not hub:
            return PlainTextResponse("Still loading, try again in a few seconds", 503)
        current = symbols()
        if request.path_params["action"] == "remove" and symbol in current:
            sql("delete from watch where symbol=?", (symbol,))
            hub.drop([symbol], [symbol])
        elif request.path_params["action"] == "add" and symbol and symbol not in current:
            if len(current) >= LIMIT:
                return PlainTextResponse(f"At most {LIMIT} symbols", 400)
            try:
                quote = fetch_quote(symbol)
            except Exception:
                return PlainTextResponse(f"Yahoo has no price for {symbol}", 400)
            sql("insert or ignore into watch values(?)", (symbol,))
            hub.put(symbol, {**quote, "session": "regular", "how": "poll"})
            hub.add([symbol], [symbol])
        return JSONResponse({"ok": True})

    return Starlette(routes=[Route("/", page), Route("/api/state", state),
                             Route("/api/{action}", change, methods=["POST"])])


def start(folder, waited=0.0):
    """Start the server once and return the address of its page. Android may call this again.

    waited is the time in seconds since Android opened the app.
    """
    global db, url, began
    with starting:
        if url:
            return url
        began = time.monotonic() - waited
        import uvicorn

        db = sqlite3.connect(Path(folder) / "trial.db", check_same_thread=False)
        new = not sql("select 1 from sqlite_master where name='watch'")
        sql("create table if not exists watch(symbol text primary key)")
        sql("create table if not exists last(symbol text primary key, name text, currency text, price real, pct real, time real)")
        if new:
            for symbol in DEFAULTS:
                sql("insert into watch values(?)", (symbol,))

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(web_app(), log_level="warning", loop="asyncio", http="h11", ws="none", lifespan="off"))
        threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True).start()
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("The local server did not start")
        mark("Page ready")
        threading.Thread(target=load_engine, args=(folder,), daemon=True).start()
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/?token={token}"
        return url
