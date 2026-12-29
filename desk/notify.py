"""What the phone should show as a notification: price alerts that rang, and new headlines.

Used by the Android app only, which calls it while it is open and, about every 15 minutes, while it is closed.
"""
import json
import re
import time
from pathlib import Path

NEWEST = 24 * 3600  # an older headline is not news any more
REMEMBER = 3 * 86400  # how long a headline that was shown is remembered
MOST_NEWS = 4  # separate notifications at one look; the rest become one line


def load(path):
    try:
        state = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    return state if isinstance(state, dict) else {}


def save(path, state):
    part = Path(path).with_suffix(".part")
    part.write_text(json.dumps(state), encoding="utf-8")
    part.replace(path)


def price_text(value):
    return f"{value:,.2f}" if abs(value) >= 1 else f"{value:.4g}"


def short(symbol, names):
    """The code on screen: the user's own, or the symbol without its crypto currency."""
    own = names.get(symbol)
    return (own.get("code") if isinstance(own, dict) else None) or re.sub(r"-(USD|EUR)$", "", symbol)


def alert_note(a, currency, names):
    verb = "is moving a lot, at" if a["kind"] == "move" else "rose to" if a["kind"] == "above" else "fell to"
    text = f"{a['name']} {verb} {price_text(a['fired_price'])}{' ' + currency if currency else ''}"
    return {"channel": "prices", "key": "|".join(str(a[k]) for k in ("symbol", "kind", "level", "fired")),
            "title": f"Price alert: {short(a['symbol'], names)}",
            "text": text + (f", {a['note']}" if a.get("note") else ""), "open": f"GP {a['symbol']}"}


def alerts(terminal, state, names, allowed):
    """Look at the waiting alerts, then return the ones that rang and were not shown yet."""
    waiting = terminal.alert_rows("where fired is null")
    book = terminal.quotes([a["symbol"] for a in waiting]) if waiting else {}
    for a in waiting:
        q = book.get(a["symbol"])
        if q and q.get("price") is not None and terminal.is_hit(a, q["price"], q.get("pct")):
            terminal.fire(a, q["price"])
    rang = terminal.alert_rows("where fired is not null and not seen")
    shown, notes = set(state.get("alerts", [])), []
    if rang and allowed:
        prices = terminal.quotes([a["symbol"] for a in rang])
        notes = [alert_note(a, (prices.get(a["symbol"]) or {}).get("currency"), names) for a in rang]
        notes = [n for n in notes if n["key"] not in shown]
        shown |= {n["key"] for n in notes}
    still = {"|".join(str(a[k]) for k in ("symbol", "kind", "level", "fired")) for a in rang}
    state["alerts"] = sorted(shown & still)
    return notes


def chosen_shares(prefs, followed):
    off = prefs.get("newsAlertOff")
    return set(followed) - set(off if isinstance(off, list) else [])


def pick_news(items, chosen, seen, since, names, now):
    """The new headlines that name a chosen share, newest first. `seen` is brought up to date."""
    for key in [k for k, when in seen.items() if now - when > REMEMBER]:
        del seen[key]
    fresh = []
    for n in sorted(items, key=lambda x: -x["time"]):
        mine = [s for s in n["symbols"] if s in chosen]
        key = re.sub(r"\W+", "", n["title"].lower())
        if mine and key not in seen and n["time"] > max(since, now - NEWEST):
            seen[key] = now
            codes = ", ".join(short(s, names) for s in mine[:3])
            fresh.append({"channel": "news", "key": key, "title": f"{codes} · {n['source']}", "text": n["title"], "url": n["url"]})
    if len(fresh) > MOST_NEWS:
        more = len(fresh) - MOST_NEWS
        fresh = fresh[:MOST_NEWS] + [{"channel": "news", "key": "more", "title": "Desk Terminal",
                                      "text": f"{more} more new headline{'s' if more > 1 else ''} about your shares", "open": "NEWS"}]
    return fresh


def check(terminal, allowed, now=None):
    """Notifications to post now, and whether there is anything to keep looking for.

    `allowed` is false while Android does not let the app show notifications: nothing is then
    counted as shown, so that it arrives once they are allowed.
    """
    now = now or time.time()
    path = terminal.DATA / "notified.json"
    state = load(path)
    prefs = terminal.ui_settings()
    names = prefs.get("names") if isinstance(prefs.get("names"), dict) else {}
    notes = alerts(terminal, state, names, allowed)
    news_on = bool(prefs.get("newsAlerts"))
    if news_on and allowed:
        chosen = chosen_shares(prefs, terminal.followed())
        if chosen:
            since = prefs.get("newsAlertSince")
            seen = state.get("news") if isinstance(state.get("news"), dict) else {}
            try:
                notes += pick_news(terminal.news_mine()["items"], chosen, seen,
                                   since if isinstance(since, (int, float)) else now, names, now)
            except Exception as e:  # no connection: the price alerts above are still shown
                print(f"[notify] news: {type(e).__name__}: {e}", flush=True)
            state["news"] = seen
    save(path, state)
    watching = news_on or bool(terminal.alert_rows("where fired is null"))
    return {"notes": notes, "watching": watching}
