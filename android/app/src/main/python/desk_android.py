"""Start Desk Terminal inside the Android app.

The terminal itself (server.py and static/) is the same as on the computer. It is packed into
desk.zip when the app is built and unpacked into the app's private folder. The modules next to
this file stand in for the libraries that do not exist on Android.
"""
import json
import os
import re
import secrets
import shutil
import socket
import sys
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qs

PORT = 8765  # a fixed port, so that the page keeps its small local settings
NOT_HERE = {"/api/filings/": "SEC filings", "/api/insiders/": "Insider trades", "/api/holdings/": "Large holders"}

token = secrets.token_urlsafe(24)
url = None
server = None
starting = threading.RLock()


def unpack(folder):
    """The program's files as real files, replaced whenever the app is updated."""
    archive = Path(__file__).with_name("desk.zip")
    with zipfile.ZipFile(archive) as z:
        stamp = f"{archive.stat().st_size}-{sum(item.CRC for item in z.infolist())}"
        target = Path(folder) / "desk"
        marker = target / ".stamp"
        if not marker.exists() or marker.read_text() != stamp:
            shutil.rmtree(target, ignore_errors=True)
            z.extractall(target)
            marker.write_text(stamp)
    return target


def guard(app):
    """Other apps on the phone can reach a local port: only the page holding this launch's key gets in."""
    cookie = f"desk_key={token}".encode()

    async def reply(send, status, body=b"", headers=()):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store"), *headers]})
        await send({"type": "http.response.body", "body": body})

    async def guarded(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        # WebViews can share cookies. Reject foreign browser requests even with a valid cookie.
        headers = dict(scope["headers"])
        host = f"127.0.0.1:{scope['server'][1]}".encode()
        if (headers.get(b"host") != host or headers.get(b"origin") not in (None, b"http://" + host)
                or headers.get(b"sec-fetch-site") not in (None, b"none", b"same-origin")):
            return await reply(send, 403, b'{"detail": "Local access only."}')
        key = parse_qs(scope.get("query_string", b"").decode("latin-1")).get("key", [""])[0]
        if scope["path"] == "/" and secrets.compare_digest(key.encode(), token.encode()):
            return await reply(send, 303, headers=[(b"location", b"/"), (b"set-cookie", cookie + b"; Path=/; HttpOnly; SameSite=Strict")])
        held = headers.get(b"cookie", b"")
        if not any(secrets.compare_digest(part.strip(), cookie) for part in held.split(b";")):
            return await reply(send, 403, b'{"detail": "Local access only."}')
        for start_of_path, what in NOT_HERE.items():
            if scope["path"].startswith(start_of_path):
                return await reply(send, 501, f'{{"detail": "{what} from the SEC are not in the phone version yet."}}'.encode())
        await app(scope, receive, send)

    return guarded


def free_port():
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listener.bind(("127.0.0.1", PORT))
    except OSError:
        listener.bind(("127.0.0.1", 0))
    return listener


def prepare(folder):
    """Unpack the program and load it, without starting anything. The news widget needs only this."""
    global server
    with starting:
        if server:
            return server
        program = unpack(folder)
        os.environ["DESK_DATA"] = str(Path(folder) / "data")
        sys.path.insert(0, str(program))
        import yfinance as yf

        yf.set_tz_cache_location(str(Path(folder) / "yfinance"))
        import server as terminal

        terminal.updater.available = lambda: None  # a new version arrives as a new Android package

        terminal.FRAMES = "'none'"  # any frame of the app's page could call the app itself (DeskAndroid)

        def no_filing_marks(symbol, zone):  # the "Filings" marks on the price chart
            raise terminal.HTTPException(501, "SEC filings are not in the phone version yet.")
        terminal.filing_marks = no_filing_marks
        server = terminal
        return server


def start(folder):
    """Start the server once and return the address of its page. Android may call this again.

    Nothing here depends on a screen, so that a background service can call it for price alerts.
    """
    global url
    with starting:
        if url:
            return url
        terminal = prepare(folder)
        import uvicorn

        listener = free_port()
        port = listener.getsockname()[1]
        os.environ["DESK_PORT"] = str(port)
        terminal.PORT, terminal.URL = port, f"http://127.0.0.1:{port}"  # requests are checked against it
        terminal.hub.start()
        threading.Thread(target=terminal.watch_alerts, daemon=True).start()
        web = uvicorn.Server(uvicorn.Config(guard(terminal.app), log_level="warning", loop="asyncio", http="h11", ws="none", lifespan="off"))
        threading.Thread(target=web.run, kwargs={"sockets": [listener]}, daemon=True).start()
        for _ in range(200):
            if web.started:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("The local server did not start")
        url = f"http://127.0.0.1:{port}/?key={token}"
        return url


def update_backup(folder, current, target):
    """Keep a validated export outside the replaceable code and APK cache. Fail closed."""
    if not 0 < current < target:
        raise ValueError("Expected a newer build")
    terminal = prepare(folder)
    destination = Path(folder) / "update-backups"
    destination.mkdir(exist_ok=True)
    with terminal.db_lock:
        payload = json.dumps(terminal.export_portfolio(), allow_nan=False).encode("utf-8")
        terminal.read_export(json.loads(payload))
        name = f"desk-{current}-to-{target}-{time.time_ns()}"
        temp = destination / (name + ".part")
        final = destination / (name + ".json")
        if final.exists():
            raise FileExistsError(name)
        with temp.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if temp.read_bytes() != payload:
            raise OSError("Backup verification failed")
        temp.rename(final)
    return final.name


def tags(symbols, names):
    """The ticker tags of one widget row. It has room for three: the last one counts the others."""
    codes = [(names.get(s) or {}).get("code") or re.sub(r"-(USD|EUR)$", "", s) for s in symbols]
    return codes if len(codes) <= 3 else codes[:2] + [f"+{len(codes) - 2}"]


def widget_news(folder):
    """The headlines for the Home screen widget, as JSON, following the choices made in Customize."""
    terminal = prepare(folder)
    prefs = terminal.ui_settings()
    choice = prefs.get("widgetNews", "All")
    if choice == "My shares":
        found = terminal.news_mine()
    elif choice in terminal.research.TOPICS:
        found = terminal.topic_news(choice)
    else:
        found = terminal.news()
    names = prefs.get("names") if isinstance(prefs.get("names"), dict) else {}
    if prefs.get("newsTagged"):  # the "Only with a ticker" switch on the NEWS page
        found = {**found, "items": [n for n in found["items"] if n["symbols"]]}
    items = [{"title": n["title"], "url": n["url"], "source": n["source"], "time": n["time"], "from": n.get("from", ""),
              "symbols": tags(n["symbols"], names)} for n in found["items"][:60]]
    return json.dumps({"items": items, "text": prefs.get("widgetText", "normal"), "theme": prefs.get("colours", "blue")})


def notifications(folder, allowed):
    """Price alerts and news to show as notifications now, as JSON (see desk/notify.py)."""
    terminal = prepare(folder)
    from desk import notify
    return json.dumps(notify.check(terminal, bool(allowed)))
