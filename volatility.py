"""Implied volatility from option prices, and how it compares with the past. No network, no database.

Volatilities are yearly and in fractions: 0.25 is 25% a year. Times are in years of 365 days.
"""
import math
import re

YEAR = 365.0
LEAST_HISTORY = 60  # readings needed before a rank means anything


def normal(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def black(forward, strike, years, vol, call):
    """Price of an option on the forward, before discounting."""
    if vol <= 0 or years <= 0:
        return max(0.0, forward - strike if call else strike - forward)
    d = vol * math.sqrt(years)
    d1 = math.log(forward / strike) / d + d / 2
    if call:
        return forward * normal(d1) - strike * normal(d1 - d)
    return strike * normal(d - d1) - forward * normal(-d1)


def implied(price, forward, strike, years, call):
    """The volatility that gives this undiscounted price, or None when no sensible one does."""
    low, high = 0.005, 6.0
    if years <= 0 or not price > black(forward, strike, years, low, call) or price >= black(forward, strike, years, high, call):
        return None
    for _ in range(60):
        middle = (low + high) / 2
        if black(forward, strike, years, middle, call) < price:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def price_of(option, now, last_trades):
    """The middle of bid and ask. With last_trades, the last price if it was traded in the 12 hours before `now`."""
    bid, ask = option.get("bid") or 0, option.get("ask") or 0
    if last_trades:
        traded = option.get("traded")
        return option.get("last") or None if traded and abs(now - traded) < 12 * 3600 else None
    if bid <= 0 or ask < bid:
        return None
    middle = (bid + ask) / 2
    return middle if ask - bid <= max(0.6 * middle, 0.1) else None


def by_strike(options, now, last_trades):
    """One price for each strike: the busiest contract when a date lists two."""
    best = {}
    for o in options:
        p = price_of(o, now, last_trades)
        if p and (o["strike"] not in best or (o.get("volume") or 0) > best[o["strike"]][1]):
            best[o["strike"]] = p, o.get("volume") or 0
    return {k: v[0] for k, v in best.items()}


def between(points, x):
    """Straight line through sorted (x, y) points, or None outside them."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return None


def expiry(calls, puts, spot, now, end, rate=0.04):
    """What the options of one date say, or None. `now` and `end` are seconds since 1970."""
    years = (end - now) / 86400 / YEAR
    if years <= 0 or not spot:
        return None
    for last_trades in (False, True):
        out = _expiry(by_strike(calls, now, last_trades), by_strike(puts, now, last_trades), spot, years, rate)
        if out:
            return {**out, "estimated": last_trades}
    return None


def _expiry(calls, puts, spot, years, rate):
    grow = math.exp(rate * years)
    both = sorted((k for k in calls.keys() & puts.keys() if abs(k / spot - 1) < 0.25), key=lambda k: abs(k - spot))[:5]
    if len(both) < 2:
        return None
    # Calls and puts of one strike give the forward price, with dividends already inside.
    guesses = sorted(k + grow * (calls[k] - puts[k]) for k in both)
    forward = guesses[len(guesses) // 2]
    if abs(forward / spot - 1) > 0.02 + 0.12 * years:
        return None
    smile = []
    near = {k for k in sorted(both, key=lambda k: abs(k - forward))[:4]}
    for k in sorted(calls.keys() | puts.keys()):
        found = []
        for side, call in ((calls, True), (puts, False)):
            # Away from the price only the option that is out of the money is reliable.
            if k in side and (k in near or call == (k >= forward)):
                v = implied(side[k] * grow, forward, k, years, call)
                if v:
                    found.append(v)
        if found:
            smile.append((k, sum(found) / len(found)))
    atm = between(smile, forward)
    if not atm:
        return None
    wide = 3.0 * atm * math.sqrt(years)
    smile = [(k, v) for k, v in smile if abs(math.log(k / forward)) <= wide and v < 4 * atm]
    # Delta of the call, falling as the strike rises: 0.75 is a 25-delta put, 0.25 a 25-delta call.
    d = lambda k, v: normal(math.log(forward / k) / (v * math.sqrt(years)) + v * math.sqrt(years) / 2)
    deltas = sorted((d(k, v), v) for k, v in smile)
    put25, call25 = between(deltas, 0.75), between(deltas, 0.25)
    return {"days": years * YEAR, "forward": forward, "vol": atm, "smile": smile,
            "skew": put25 - call25 if put25 and call25 else None}


def at_days(terms, days, key="vol"):
    """Volatility for exactly this many days, from the two dates around it."""
    points = sorted((t["days"], t[key]) for t in terms if t.get(key) is not None)
    if key == "vol":  # variance adds up over time, volatility does not
        total = between([(d, v * v * d) for d, v in points], days)
        if total is not None:
            return math.sqrt(total / days) if total > 0 else None
    else:
        value = between(points, days)
        if value is not None:
            return value
    close = [(abs(d - days), v) for d, v in points if days * 0.5 <= d <= days * 1.75]
    return min(close)[1] if close else None


def move(vol, days):
    """How far the price goes, up or down, in about two cases out of three."""
    return vol * math.sqrt(days / YEAR)


def realised(closes, window=20):
    """Volatility of the last `window` daily changes, day by day. closes: [(day, close)] -> [(day, volatility)]."""
    rows = [(d, c) for d, c in closes if c and c > 0]
    steps = [(d, math.log(c / before)) for (_, before), (d, c) in zip(rows, rows[1:])]
    out = []
    for i in range(window, len(steps) + 1):
        part = [x for _, x in steps[i - window:i]]
        mean = sum(part) / window
        out.append((steps[i - 1][0], math.sqrt(sum((x - mean) ** 2 for x in part) / (window - 1) * 252)))
    return out


def standing(values, now):
    """Where `now` sits among the readings of the last year: rank between low and high, and share of days below it."""
    values = [v for v in values if v is not None]
    if now is None or len(values) < LEAST_HISTORY:
        return {"rank": None, "percentile": None, "low": None, "high": None, "count": len(values)}
    low, high = min([*values, now]), max([*values, now])
    return {"rank": (now - low) / (high - low) * 100 if high > low else 50.0,
            "percentile": sum(v < now for v in values) / len(values) * 100, "low": low, "high": high, "count": len(values)}


def pick_dates(days, wanted=(7, 14, 30, 45, 60, 90, 180, 365)):
    """Which of the listed dates to read: the ones nearest to the wanted lengths, and both around 30 days."""
    days = [d for d in days if d >= 2]
    chosen = {min(days, key=lambda d: abs(d - w)) for w in wanted} if days else set()
    return sorted(chosen | set(around(days)))


def around(days, target=30):
    """The last date up to `target` days and the first one after it."""
    before, after = [d for d in days if 5 <= d <= target], [d for d in days if d > target]
    return ([max(before)] if before else []) + ([min(after)] if after else [])


# ---------------------------------------------------------------- what stands in for a security without options

# Volatility indices that already exist for one security: (index, who calculates it).
GAUGE_OF = {
    **dict.fromkeys(("^SPX", "^GSPC", "SPY", "VOO", "IVV"), "^VIX"), **dict.fromkeys(("^NDX", "QQQ", "QQQM"), "^VXN"),
    **dict.fromkeys(("^DJI", "DIA"), "^VXD"), "GLD": "^GVZ", "USO": "^OVX", "SLV": "^VXSLV", "TLT": "^VXTLT", "EFA": "^VXEFA", "EWZ": "^VXEWZ",
    "FXI": "^VXFXI", "GDX": "^VXGDX", "AAPL": "^VXAPL", "AMZN": "^VXAZN", "GOOGL": "^VXGOG", "GOOG": "^VXGOG", "GS": "^VXGS", "IBM": "^VXIBM",
    "^STOXX50E": "V2TX", "^GDAXI": "V1X",
}
SAME = {  # the same thing under another symbol, one that has options
    "^GSPC": "^SPX", "^DJI": "DIA", "GC=F": "GLD", "SI=F": "SLV", "CL=F": "USO", "BZ=F": "BNO", "NG=F": "UNG", "HG=F": "CPER", "PL=F": "PPLT",
    "BTC-USD": "IBIT", "BTC-EUR": "IBIT", "ETH-USD": "ETHA", "ETH-EUR": "ETHA",
}
THINGS = {"Gold": "GLD", "Silver": "SLV", "Platinum": "PPLT", "Palladium": "PALL", "Bitcoin": "IBIT", "Ethereum": "ETHA"}
INDEX_FUNDS = [(r"s ?& ?p ?500", "^SPX"), (r"nasdaq[ -]?100", "^NDX"), (r"russell 2000", "^RUT"), (r"dow jones industrial", "DIA"),
               (r"euro stoxx 50", "^STOXX50E"), (r"\bdax\b", "^GDAXI"), (r"msci (em|emerging markets)( imi)?\b", "EEM")]
# A fund that takes only a part of an index, or multiplies it, does not move like it.
NOT_PLAIN = re.compile(r"leverag|short|inverse|bear|bull|\b-?[1-5](\.\d)?x\b|equal|sector|dividend|momentum|quality|value|growth|low vol|min(imum)? vol|covered|buywrite|premium|income|"
                       r"information technology|financials|health|energy|utilities|staples|discretionary|industrials|materials|communication|ex[ -]|asia|china|latin|europe\b|screened|esg|sri|climate|paris|small|mid ?cap|m?dax ?50|tecdax|divdax", re.I)


def follows(symbol, name, thing=None):
    """What a security follows, when it is known: a symbol that has options or a volatility index."""
    if symbol in SAME:
        return SAME[symbol]
    if thing in THINGS:
        return THINGS[thing]
    if re.search(r"\b(etf|ucits|index|fund|tracker)\b", name, re.I) and not NOT_PLAIN.search(name):
        return next((s for pattern, s in INDEX_FUNDS if re.search(pattern, name, re.I)), None)
    return None
