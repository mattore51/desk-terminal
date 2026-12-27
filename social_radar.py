"""Opt-in Social Radar pilot. Independent sources, no invented sentiment.

Only the public Tradestie aggregate endpoint and Bluesky Jetstream are enabled
by this prototype. No portfolio, credentials or post text leave Desk. Records
are kept in bounded process memory, not in persistent user data.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import hashlib
import json
import math
import re
import threading
import time
from urllib.request import Request, urlopen

TRADE_URL = "https://tradestie.com/v1/apps/reddit"
BLUE_URL = ("wss://jetstream.us-east.bsky.network/xrpc/"
            "network.bsky.jetstream.subscribeEvents?collections=app.bsky.feed.post&kinds=commit")
SOURCES = ("tradestie", "bluesky")
WINDOWS = (900, 3600, 86400)
MAX_POSTS = 30000
TICKER = re.compile(r"[A-Z][A-Z0-9.\-]{0,9}\Z")
CASHTAG = re.compile(r"(?<![\w$])\$([A-Za-z][A-Za-z0-9]{0,5})(?!\w|[.-]\w)")
# First-pass labels only: explicit directional vocabulary (one candidate per post).
# Negation and conditional phrases are intentionally left unresolved.
BULL = re.compile(r"\b(?:bullish|bull case)\b", re.I)
BEAR = re.compile(r"\b(?:bearish|bear case)\b", re.I)
AMBIG = re.compile(r"\b(?:not|never|no|if|unless|maybe|was|were|sarcasm)\b|\?", re.I)


def day_ny(now):
    return datetime.fromtimestamp(now, ZoneInfo("America/New_York")).date().isoformat()


def normalize_tradestie(data):
    """Provider sentiment score is NOT a percentage, nor a price forecast."""
    if not isinstance(data, list):
        raise ValueError("Unexpected Tradestie payload")
    out = {}
    for item in data[:100]:
        if not isinstance(item, dict):
            continue
        ticker = item.get("ticker")
        count = item.get("no_of_comments")
        polarity = item.get("sentiment")
        score = item.get("sentiment_score")
        if not isinstance(ticker, str) or not TICKER.fullmatch(ticker):
            continue
        if type(count) is not int or count < 0:
            continue
        if type(score) not in (int, float) or not math.isfinite(score) or abs(score) > 1:
            score = None
        if polarity not in ("Bullish", "Bearish", "Neutral"):
            polarity = "Unclear"
        # Duplicate aggregate rows cannot safely be added together.
        if ticker not in out or count > out[ticker]["mentions"]:
            out[ticker] = {"ticker": ticker, "mentions": count, "score": score,
                           "polarity": polarity, "bullish_pct": None, "bearish_pct": None,
                           "unclear_pct": None, "verified": False}
    if data and not out:
        raise ValueError("No valid Tradestie rows")
    return sorted(out.values(), key=lambda x: (-x["mentions"], x["ticker"]))


def consecutive_deltas(rows, old_rows, prior_delta, comparable):
    """Same requested date, adjacent valid snapshots only (missing row is unknown)."""
    if not comparable:
        return {}, {}
    old = {r["ticker"]: r["mentions"] for r in old_rows}
    delta = {r["ticker"]: r["mentions"] - old[r["ticker"]]
             for r in rows if r["ticker"] in old and r["mentions"] >= old[r["ticker"]]}
    # A small baseline can exaggerate a percentage; only show growth on nontrivial intervals.
    growth = {tag: round(100 * (n - prior_delta[tag]) / prior_delta[tag], 1)
              for tag, n in delta.items() if prior_delta.get(tag, 0) >= 5 and n >= 5}
    return delta, growth


def tradestie_fetch(day):
    req = Request(TRADE_URL + "?date=" + day,
                  headers={"Accept": "application/json", "User-Agent": "DeskTerminal/SocialRadar"})
    with urlopen(req, timeout=12) as res:
        data = res.read(512_001)
    if len(data) > 512_000:
        raise ValueError("Oversized Tradestie response")
    return normalize_tradestie(json.loads(data))


def direction(text, tickers):
    if len(tickers) != 1 or AMBIG.search(text):
        return "unclear"
    b, s = bool(BULL.search(text)), bool(BEAR.search(text))
    return "bullish" if b and not s else "bearish" if s and not b else "unclear"


def event_time(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.timestamp() if dt.tzinfo else None
    except (ValueError, AttributeError, OverflowError):
        return None


def digest(*values):
    return hashlib.sha256("\0".join(values).encode()).hexdigest()


class BlueSample:
    """Bounded, process-local explicit cashtag sample, with no raw text stored."""
    def __init__(self):
        self.posts = {}
        self.since = None
        self.last = None
        self.cursor = None
        self.max_seq = None
        self.last_prune = 0
        self.overflow = False

    def begin(self, now):
        # A disconnect is a coverage gap, even if a cursor is resumed.
        self.since = now
        self.last = None
        self.overflow = False

    def prune(self, now):
        self.last_prune = now
        cutoff = now - 2 * max(WINDOWS)
        self.posts = {k: v for k, v in self.posts.items() if v["at"] >= cutoff}

    def ingest(self, payload, now):
        if not isinstance(payload, dict) or payload.get("collection") != "app.bsky.feed.post":
            return
        if not all(isinstance(payload.get(k), str) and payload[k] for k in ("did", "rkey")):
            return
        seq = payload.get("seq")
        self.last = now
        if type(seq) is int and seq > 0:
            self.cursor = max(self.cursor or 0, seq)
            if self.max_seq is not None and seq <= self.max_seq:
                return
            self.max_seq = seq
        if now - self.last_prune >= 60:
            self.prune(now)
        key = digest(payload["did"], payload["rkey"])
        previous = self.posts.get(key)
        op = payload.get("operation")
        if op == "delete":
            self.posts.pop(key, None)
            return
        if op not in ("create", "update"):
            return
        # A repeated replay must not modify the same record twice.
        if previous and type(seq) is int and type(previous["seq"]) is int and seq <= previous["seq"]:
            return
        record = payload.get("record")
        if not isinstance(record, dict) or not isinstance(record.get("text"), str):
            return
        text = record["text"][:4096]
        tickers = sorted(set(tag.upper() for tag in CASHTAG.findall(text)))[:12]
        # Use the original creation event for edits; a replay does not refresh its age.
        at = previous["at"] if previous else event_time(record.get("createdAt"))
        if at is None:
            at = event_time(payload.get("time"))
        if at is None or at > now + 60 or at < now - 2 * max(WINDOWS):
            return
        if not tickers:
            self.posts.pop(key, None)
            return
        if len(self.posts) >= MAX_POSTS and key not in self.posts:
            self.overflow = True
            return
        self.posts[key] = {"at": at, "tags": tickers, "author": digest(payload["did"]),
                           "text_key": digest(" ".join(text.lower().split())),
                           "direction": direction(text, tickers), "seq": seq}

    def rows(self, now, seconds, connected):
        self.prune(now)
        current, previous = defaultdict(list), defaultdict(list)
        complete = (connected and self.since is not None and
                    now - self.since >= seconds and not self.overflow)
        comparable = complete and now - self.since >= 2 * seconds
        # Text duplicates within a window count only once per cashtag. Separate windows.
        seen = set()
        for post in sorted(self.posts.values(), key=lambda p: p["at"], reverse=True):
            age = now - post["at"]
            if not 0 <= age < 2 * seconds:
                continue
            period = 0 if age < seconds else 1
            for tag in post["tags"]:
                marker = (period, tag, post["text_key"])
                if marker in seen:
                    continue
                seen.add(marker)
                (current if period == 0 else previous)[tag].append(post)
        out = []
        for tag, posts in current.items():
            n = len(posts)
            authors = len(set(p["author"] for p in posts))
            counts = Counter(p["direction"] for p in posts)
            prior = len(previous[tag])
            growth = round(100 * (n - prior) / prior, 1) if comparable and prior >= 5 and n >= 5 else None
            # Explicit labels only, not a general-purpose NLP prediction. Tiny samples hidden.
            enough = n >= 20 and authors >= 10 and complete
            out.append({"ticker": tag, "mentions": n, "authors": authors,
                        "bullish": counts["bullish"], "bearish": counts["bearish"], "unclear": counts["unclear"],
                        "bullish_pct": round(100 * counts["bullish"] / n, 1) if enough else None,
                        "bearish_pct": round(100 * counts["bearish"] / n, 1) if enough else None,
                        "unclear_pct": round(100 * counts["unclear"] / n, 1) if enough else None,
                        "previous_mentions": prior if comparable else None, "growth_pct": growth,
                        "new": comparable and prior == 0 and n >= 5, "verified": False,
                        "sample": "adequate volume" if enough else "limited sample"})
        return sorted(out, key=lambda x: (-x["mentions"], x["ticker"]))[:150], complete, comparable


class Radar:
    """One local collector per source; source start is always an explicit opt-in."""
    def __init__(self, clock=time.time, fetch=tradestie_fetch):
        self.clock, self.fetch = clock, fetch
        self.lock = threading.RLock()
        self.stops = {}
        self.threads = {}
        self.info = {s: {"enabled": False, "status": "off", "last_success": None} for s in SOURCES}
        self.trade_rows = []
        self.trade_day = None
        self.trade_delta = {}
        self.trade_growth = {}
        self.blue = BlueSample()

    def set_enabled(self, source, enabled):
        if source not in SOURCES or type(enabled) is not bool:
            raise ValueError("Unknown social source or invalid option.")
        with self.lock:
            info = self.info[source]
            if enabled == info["enabled"]:
                return
            info["enabled"] = enabled
            info["status"] = "starting" if enabled else "off"
            if not enabled:
                self.stops[source].set()
                info["last_success"] = None
                if source == "tradestie":
                    self.trade_rows, self.trade_day, self.trade_delta, self.trade_growth = [], None, {}, {}
                else:
                    self.blue = BlueSample()
                return
            if self.threads.get(source) and self.threads[source].is_alive():
                # Do not create two collectors while the previous socket is closing.
                info["enabled"] = False
                info["status"] = "stopping"
                raise RuntimeError("The previous collector is stopping. Try again shortly.")
            stop = self.stops[source] = threading.Event()
            run = self._tradestie if source == "tradestie" else self._bluesky
            self.threads[source] = threading.Thread(target=run, args=(stop,), daemon=True,
                                                      name="desk-social-" + source)
            self.threads[source].start()

    def _tradestie(self, stop):
        while not stop.is_set():
            now = self.clock()
            day = day_ny(now)
            try:
                rows = self.fetch(day)
                with self.lock:
                    if stop.is_set():
                        return
                    info = self.info["tradestie"]
                    last = info["last_success"]
                    # Only differences between adjacent snapshots requested for the same date.
                    good = self.trade_day == day and last is not None and 600 <= now - last <= 1200
                    self.trade_delta, self.trade_growth = consecutive_deltas(
                        rows, self.trade_rows, self.trade_delta, good and info["status"] == "ready")
                    self.trade_rows, self.trade_day = rows, day
                    info.update(status="ready", last_success=self.clock())
                stop.wait(900)
            except Exception:
                with self.lock:
                    if not stop.is_set():
                        self.info["tradestie"]["status"] = "unavailable"
                stop.wait(900)  # Respect source cadence and rate limits even on errors.

    def _bluesky(self, stop):
        try:
            from websockets.sync.client import connect
        except ImportError:
            with self.lock:
                if not stop.is_set():
                    self.info["bluesky"]["status"] = "dependency missing"
            return
        delay = 5
        while not stop.is_set():
            with self.lock:
                cursor = self.blue.cursor
            uri = BLUE_URL + ("&cursor=" + str(cursor) if cursor else "")
            opened = False
            try:
                with connect(uri, subprotocols=["xrpc.v1.json"], open_timeout=10,
                             close_timeout=2, max_size=1048576, max_queue=32) as ws:
                    opened = True
                    with self.lock:
                        if stop.is_set():
                            return
                        self.blue.begin(self.clock())
                        self.info["bluesky"].update(status="connected", last_success=None)
                    while not stop.is_set():
                        try:
                            raw = ws.recv(timeout=5)
                        except TimeoutError:
                            with self.lock:
                                last = self.blue.last or self.blue.since
                                if last is not None and self.clock() - last > 45:
                                    raise ConnectionError("Silent stream")
                            continue
                        payload = json.loads(raw).get("payload")
                        with self.lock:
                            if stop.is_set():
                                return
                            now = self.clock()
                            self.blue.ingest(payload, now)
                            self.info["bluesky"]["last_success"] = self.blue.last
                        delay = 5
            except Exception:
                with self.lock:
                    if stop.is_set():
                        return
                    self.info["bluesky"]["status"] = "reconnecting"
                    # Preserve cursor on a dropped established socket; fall back to live
                    # if the next resume handshake fails. Coverage restarts conservatively.
                    if not opened and cursor:
                        self.blue.cursor = None
                if stop.wait(delay):
                    return
                delay = min(delay * 2, 300)

    def overview(self, window=3600):
        if window not in WINDOWS:
            raise ValueError("Unknown social window.")
        with self.lock:
            now = self.clock()
            # Copy under lock so request serialization never races collector mutation.
            t, b = (dict(self.info[s]) for s in SOURCES)
            t["stale"] = t["last_success"] is None or now - t["last_success"] > 1200 or t["status"] != "ready" or self.trade_day != day_ny(now)
            t["date"] = self.trade_day
            t["rows"] = [dict(r, new_mentions=self.trade_delta.get(r["ticker"]) if not t["stale"] else None,
                              growth_pct=self.trade_growth.get(r["ticker"]) if not t["stale"] else None,
                              sample="limited sample" if r["mentions"] < 20 else "provider count")
                         for r in self.trade_rows] if t["enabled"] else []
            b["stale"] = b["last_success"] is None or now - b["last_success"] > 45 or b["status"] != "connected"
            rows, complete, comparable = self.blue.rows(now, window, b["enabled"] and not b["stale"])
            b.update(rows=rows if b["enabled"] else [], complete=complete, comparable=comparable,
                     observed_since=self.blue.since, capped=self.blue.overflow)
            return {"now": now, "window": window, "tradestie": t, "bluesky": b,
                    "x": {"status": "not connected"}, "stocktwits": {"status": "not connected"}}
