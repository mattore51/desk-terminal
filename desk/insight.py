"""Market insight: a few plain sentences about one security, built from free data. No network, no database.

Nothing here is written by an AI and nothing is guessed: each sentence restates one figure or headline,
and a part without data is left out.
"""
import re
from datetime import date, datetime, timedelta, timezone

# The index a share is compared with, by the ending of its Yahoo symbol.
BENCHMARKS = {"": ("^GSPC", "S&P 500"), "MI": ("FTSEMIB.MI", "FTSE MIB"), "DE": ("^GDAXI", "DAX")}
EUROPE = ("PA", "AS", "MC", "BR", "LS", "HE", "VI", "IR")

# Automatic filings reports that flood company searches and say nothing about the company.
NOISE = re.compile(r"marketbeat|short interest|stake in|holdings? in |position in |shares? (of .* )?(sold|bought|purchased|acquired) by|"
                   r"stock price|quote & history|market cap|stock analysis|seasonal returns|price target history|\b[A-Z]{2,5}:[A-Z0-9]{2,}|"
                   r"\b(buys|sells|acquires|purchases|trims|lowers|boosts|raises|cuts) .*\b(shares|stake|position|holdings)\b", re.I)


def benchmark(symbol):
    if re.search(r"[\^=-]", symbol):
        return None
    ending = symbol.rsplit(".", 1)[1] if "." in symbol else ""
    return ("^STOXX50E", "Euro Stoxx 50") if ending in EUROPE else BENCHMARKS.get(ending)


def change(closes, days, today):
    """Percent from the last close on or before `days` ago to the latest one. `closes` is [(date, close)], oldest first."""
    before = [c for d, c in closes if d <= today - timedelta(days=days)]
    return (closes[-1][1] / before[-1] - 1) * 100 if before and before[-1] else None


def biggest_day(closes, today, days=30):
    """The largest one-day move of the last month, if it is large enough to be worth naming."""
    moves = [(d, (c / p - 1) * 100) for (_, p), (d, c) in zip(closes, closes[1:]) if p and d > today - timedelta(days=days)]
    day, pct = max(moves, key=lambda m: abs(m[1]), default=(None, 0))
    return {"day": day, "pct": pct} if day and abs(pct) >= 3 else None


def _move(pct):
    return f"{'up' if pct >= 0 else 'down'} {abs(pct):.1f}%"


def _day(d):
    return f"{d.day} {d:%b}"


def price_line(closes, today, index=None):
    """`index` is (name, closes) of the market the share belongs to."""
    if len(closes) < 2:
        return None
    month, year = change(closes, 30, today), change(closes, 365, today)
    if month is None:
        return None
    text = f"{_move(month).capitalize()} in a month"
    other = change(index[1], 30, today) if index and index[1] else None
    if other is not None:
        text += f" ({index[0]} {_move(other)})"
    if year is not None:
        text += f", {_move(year)} in a year"
    high = max(c for d, c in closes if d > today - timedelta(days=365))
    gap = (1 - closes[-1][1] / high) * 100
    return text + (". At its highest close of the year." if gap < .5 else f". {gap:.0f}% below its highest close of the year.")


def results_line(past, upcoming, estimated, today):
    """`past` is (date, reported EPS, expected EPS); `upcoming` the next release date."""
    parts = []
    if past:
        day, reported, expected = past
        verdict = "came out"
        if expected is not None:
            gap = reported - expected
            verdict = "matched expectations" if abs(gap) < max(.005, abs(expected) * .01) else \
                f"{'beat' if gap > 0 else 'missed'} expectations" + (f" by {abs(gap / expected) * 100:.0f}%" if expected else "")
        parts.append(f"Latest results ({_day(day)}) {verdict}.")
    if upcoming and upcoming >= today:
        parts.append(f"Next results {'around' if estimated else 'on'} {_day(upcoming)}.")
    return " ".join(parts) or None


def analysts_line(target, price, count):
    if not target or not price or not count:
        return None
    gap = (target / price - 1) * 100
    if abs(gap) < 1:
        where = "about equal to the price"
    else:
        where = f"{abs(gap):.0f}% {'above' if gap > 0 else 'below'} the price"
    return f"The average analyst target is {where} ({count} analyst{'' if count == 1 else 's'})."


def dividend_line(ex_date, today):
    return f"Next ex-dividend date: {_day(ex_date)}." if ex_date and ex_date >= today else None


def relevant(items, words, limit):
    """Newest headlines that name the company, without automatic filings spam or repeats."""
    named = re.compile(rf"(?<![\w-]){re.escape(words)}(?!\w)", re.I) if words else None
    out, seen = [], []
    for n in sorted(items, key=lambda x: -x["time"]):
        title = n["title"]
        if named and not named.search(title) or NOISE.search(title) or NOISE.search(n.get("source", "")):
            continue
        key = {w for w in re.findall(r"\w+", title.lower()) if len(w) > 3}
        if any(len(key & k) > .6 * min(len(key), len(k)) for k in seen):
            continue
        seen.append(key)
        out.append(n)
        if len(out) == limit:
            break
    return out


def around(items, day):
    """Headlines published from the day before to the day of a price move."""
    wanted = {day - timedelta(days=1), day}
    return [n for n in items if datetime.fromtimestamp(n["time"], timezone.utc).date() in wanted]


def iso_day(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None
