"""Live prices: one Yahoo Finance stream shared by every open page.

Symbols the stream does not cover (many European ETFs) are polled instead.
"""
import asyncio
import threading
import time
from collections import Counter

import yfinance as yf

SESSIONS = {0: "pre-market", 1: "regular", 2: "after hours", 3: "extended", 4: "overnight"}
MAX_SYMBOLS = 220


class Hub:
    def __init__(self, fetch_quote):
        self.fetch_quote = fetch_quote
        self.ticks, self.seq = {}, 0
        self.wanted, self.focus = Counter(), Counter()
        self.last_push, self.pushes = 0.0, 0
        self.polled = {}
        self.lock = threading.Lock()

    def start(self):
        threading.Thread(target=lambda: asyncio.run(self._stream()), daemon=True).start()
        threading.Thread(target=self._poll, daemon=True).start()

    def add(self, symbols, focus):
        with self.lock:
            self.wanted.update(symbols)
            self.focus.update(focus)

    def drop(self, symbols, focus):
        with self.lock:
            self.wanted.subtract(symbols)
            self.focus.subtract(focus)
            self.wanted += Counter()
            self.focus += Counter()

    def put(self, symbol, tick):
        with self.lock:
            old = self.ticks.get(symbol)
            if old and old["time"] and tick["time"] and tick["time"] < old["time"]:
                return
            if old and old["price"] == tick["price"] and tick["how"] == "poll":
                return
            self.seq += 1
            self.ticks[symbol] = {**tick, "symbol": symbol, "seq": self.seq, "seen": time.time()}

    def _on_message(self, m):
        price = m.get("price")
        if not m.get("id") or not price:
            return
        scale = 0.01 if m.get("currency") == "GBp" or (m["id"].endswith(".L") and not m.get("currency")) else 1
        self.last_push = time.time()
        self.pushes += 1
        self.put(m["id"], {
            "price": round(price * scale, 8), "change": m.get("change", 0.0) * scale, "pct": m.get("change_percent", 0.0),
            "time": int(m.get("time", 0)) / 1000, "session": SESSIONS.get(m.get("market_hours", 0), "regular"), "how": "stream"})

    async def _stream(self):
        while True:
            ws = yf.AsyncWebSocket(verbose=False)
            sent, listener = set(), None
            try:
                while True:
                    new = set(list(self.wanted)[:MAX_SYMBOLS]) - sent
                    if new:
                        await ws.subscribe(sorted(new))
                        sent |= new
                    if sent and listener is None:
                        listener = asyncio.create_task(ws.listen(self._on_message))
                    if listener and listener.done():
                        break
                    await asyncio.sleep(0.5)
            except Exception as e:
                print(f"[live] stream interrupted: {type(e).__name__}", flush=True)
            if listener:
                listener.cancel()
            await asyncio.sleep(5)

    def _poll(self):
        """Refresh what the stream leaves silent: often on screen, rarely if closed."""
        while True:
            time.sleep(1)
            now = time.time()
            due = []
            for s in list(self.wanted):
                tick = self.ticks.get(s)
                if tick and tick["how"] == "stream" and now - tick["seen"] < 45:
                    continue
                at, stamp = self.polled.get(s, (0, now))
                asleep = stamp and now - stamp > 3600
                gap = 180 if asleep else 10 if s in self.focus else 30
                if now - at >= gap:
                    due.append((at, s))
            for _, s in sorted(due)[:3]:  # at most three requests a second
                stamp = now
                try:
                    q = self.fetch_quote(s)
                    stamp = q["time"]
                    self.put(s, {"price": q["price"], "change": q["change"], "pct": q["pct"], "time": q["time"], "session": "regular", "how": "poll"})
                except Exception:
                    pass
                self.polled[s] = (time.time(), stamp)
