"""New York Stock Exchange calendar: official holidays and hours, with a rule-based fallback."""
import html
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import requests

PAGE = "https://www.nyse.com/markets/hours-calendars"
NY = ZoneInfo("America/New_York")
AGENT = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return date(y, f // 31, f % 31 + 1)


def nth(y, month, weekday, n):
    if n > 0:
        first = date(y, month, 1)
        return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = date(y + month // 12, month % 12 + 1, 1) - timedelta(1)
    return last - timedelta((last.weekday() - weekday) % 7)


def by_rule(y):
    """Holidays and 1 pm closes that follow from the exchange's standing rules."""
    def observed(d, saturday=True):
        return d + timedelta(1) if d.weekday() == 6 else (d - timedelta(1) if saturday else None) if d.weekday() == 5 else d
    thanks = nth(y, 11, 3, 4)
    closed = {observed(date(y, 1, 1), False): "New Year's Day", nth(y, 1, 0, 3): "Martin Luther King Jr. Day", nth(y, 2, 0, 3): "Washington's Birthday",
              easter(y) - timedelta(2): "Good Friday", nth(y, 5, 0, -1): "Memorial Day", observed(date(y, 6, 19)): "Juneteenth",
              observed(date(y, 7, 4)): "Independence Day", nth(y, 9, 0, 1): "Labor Day", thanks: "Thanksgiving Day", observed(date(y, 12, 25)): "Christmas Day"}
    closed.pop(None, None)
    early = [d for d in (date(y, 7, 3), thanks + timedelta(1), date(y, 12, 24)) if d.weekday() < 5 and d not in closed]
    return closed, early


def parse(page):
    """Read the holiday table and the early closes from the official page."""
    page = re.sub(r"<sup.*?</sup>", "", page, flags=re.S)
    text = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
    closed = {}
    for table in re.findall(r"<table.*?</table>", page, re.S):
        rows = [[text(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)] for r in re.findall(r"<tr.*?</tr>", table, re.S)]
        years = [int(m[0]) if (m := re.findall(r"20\d\d", c)) else None for c in (rows[0] if rows else [])]
        if sum(y is not None for y in years) < 2:
            continue
        for r in rows[1:]:
            for y, cell in zip(years, r):
                m = y and re.search(rf"({'|'.join(MONTHS)}) (\d{{1,2}})", cell)
                if m:
                    closed.setdefault(y, {})[date(y, MONTHS[m[1]], int(m[2]))] = r[0]
        break
    early = set()
    for sentence in re.findall(r"close early at 1:00 p\.m\..*?(?=close early|</p>|$)", text(page))[:6]:
        for month, day, year in re.findall(rf"({'|'.join(MONTHS)}) (\d{{1,2}}), (20\d\d)", sentence[:400]):
            early.add(date(int(year), MONTHS[month], int(day)))
    return closed, early


def fetch():
    r = requests.get(PAGE, headers=AGENT, timeout=25)
    r.raise_for_status()
    closed, early = parse(r.text)
    closed = {y: d for y, d in closed.items() if 8 <= len(d) <= 14}  # anything else means that the page changed shape
    if not closed or not early:
        raise ValueError("the calendar page was not understood")
    return closed, early


def calendar(official=None):
    today = datetime.now(NY).date()
    this = today.year
    days, sources = {}, {}
    for y in range((today - timedelta(7)).year, this + 3):
        closed, early = by_rule(y)
        if official and y in official[0]:
            closed, early = official[0][y], [d for d in official[1] if d.year == y]
            sources[y] = "nyse.com"
        else:
            sources[y] = "calculated"
        days |= {str(d): {"name": n, "closed": True} for d, n in closed.items()}
        days |= {str(d): {"name": "Closes at 1:00 pm", "closed": False} for d in early}
    at = lambda d, h, m=0: datetime.combine(d, time(h, m), NY).timestamp()
    # Keep the last close for the timeline even on Sundays and long weekends.
    d = today - timedelta(1)
    while d.weekday() >= 5 or days.get(str(d), {}).get("closed"):
        d -= timedelta(1)
    sessions = []
    while len(sessions) < 13:
        info = days.get(str(d))
        if d.weekday() < 5 and not (info and info["closed"]):
            short = info is not None
            sessions.append({"date": str(d), "pre": at(d, 4), "open": at(d, 9, 30), "close": at(d, 13 if short else 16), "post": at(d, 17 if short else 20), "short": short})
        d += timedelta(1)
    sources.pop(this - 1, None)
    return {"days": {k: v for k, v in sorted(days.items()) if k >= str(this)}, "sources": sources, "sessions": sessions, "page": PAGE}
