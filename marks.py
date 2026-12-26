"""Events drawn on the price chart. No network, no database.

An event has a `day` (YYYY-MM-DD) and, only when the source really gives a time, `at` (epoch seconds).
A record with a date and no time stays without one: nothing here invents it.
"""
from datetime import datetime

KINDS = ("trades", "earnings", "filings", "news")
FILING_FORMS = {"10-K", "10-Q", "8-K", "20-F", "40-F", "6-K", "S-1", "S-3", "DEF 14A", "SC 13D", "SC 13G", "SCHEDULE 13D", "SCHEDULE 13G"}


def wanted(text):
    """The kinds asked for, in a fixed order, without unknown ones."""
    asked = set(str(text or "").split(","))
    return [k for k in KINDS if k in asked]


def timed(kind, moment, zone, title, source, **more):
    """An event with a real instant. `moment` is an aware datetime or epoch seconds."""
    at = moment if isinstance(moment, (int, float)) else moment.timestamp()
    return {"kind": kind, "at": int(at), "day": datetime.fromtimestamp(at, zone).date().isoformat(), "title": title, "source": source, **more}


def dated(kind, day, title, source, **more):
    return {"kind": kind, "at": None, "day": str(day)[:10], "title": title, "source": source, **more}


def trades(rows):
    """Rows of (date, side, quantity, amount_eur, platform, at_time) from the user's own entries."""
    out = []
    for day, side, quantity, euro, platform, clock in rows:
        word = "Bought" if side == "buy" else "Sold"
        money = "" if euro is None else f" for €{euro:,.2f}"
        out.append(dated("trades", day, f"{word} {quantity:,.6g}{money}", platform, side=side, quantity=quantity, euro=euro,
                         detail=f"Time in your broker file: {clock} (time zone not stated)" if clock else ""))
    return out


def earnings(table, zone, now):
    """Past results from yfinance's table, indexed by time of release. Yahoo gives the hour only."""
    out = []
    if table is None:
        return out
    for moment, row in table.iterrows():
        if moment.timestamp() > now:
            continue
        reported, expected = row.get("Reported EPS"), row.get("EPS Estimate")
        parts = [f"{name} {value:,.2f}" for name, value in (("EPS", reported), ("expected", expected)) if value == value and value is not None]
        title = "Earnings results" + (f": {', '.join(parts)}" if parts else "")
        local = moment.to_pydatetime().astimezone(zone)
        if local.hour == 0 and local.minute == 0:
            out.append(dated("earnings", local.date(), title, "Yahoo Finance"))
        else:
            out.append(timed("earnings", local, zone, title, "Yahoo Finance", detail="Yahoo gives the hour only"))
    return out


def news(items, zone):
    return [timed("news", n["time"], zone, n["title"], n["source"], url=n["url"]) for n in items if n.get("time")]
