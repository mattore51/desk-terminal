"""Work out the dividends of a holding. No network, no database.

Amounts per share follow Yahoo Finance: they are adjusted for later splits, so share
counts are converted to the same units before multiplying.

A dividend belongs to whoever held the share before its ex-date. Recorded purchases and
sales say how many shares were held on each day. Shares with no recorded purchase are
counted only when the user says since when they were held.
"""
from datetime import timedelta

UNITS = {"GBp": ("GBP", 0.01), "GBX": ("GBP", 0.01), "ZAc": ("ZAR", 0.01), "ILA": ("ILS", 0.01)}  # quoted in cents
NOISE = 1e-9


def factor(splits, day):
    """Shares of today for one share held on `day`."""
    out = 1.0
    for when, ratio in splits:
        if when > day and ratio > 0:
            out *= ratio
    return out


def in_order(trades):
    return sorted(trades, key=lambda t: (t[0], t[1] != "buy"))


def untraced(quantity, trades, splits):
    """Shares held today, or sold, that no recorded purchase explains."""
    net = sum((q if side == "buy" else -q) * factor(splits, day) for day, side, q in trades)
    base = quantity - net
    return base if base > NOISE * max(1.0, quantity) else 0.0


def shares_on(ex, quantity, trades, splits, since):
    """Shares (in today's units) that receive the dividend with this ex-date. Sales take the oldest shares first."""
    base, bought = untraced(quantity, trades, splits), 0.0
    for day, side, q in in_order(trades):
        if day >= ex:
            break
        q *= factor(splits, day)
        if side == "buy":
            bought += q
        else:
            old = min(base, q)
            base, bought = base - old, max(0.0, bought - (q - old))
    return bought + (base if since and since < ex else 0.0)


def last_year(pays, today):
    """Dividends per share with an ex-date in the last twelve months."""
    return sum(v for day, v in pays if today - timedelta(days=365) < day <= today)


def events(data, quantity, trades, since, today):
    """Every dividend of one holding, oldest first, and the next one if it is already announced.

    data holds pays [(ex-date, per share)], splits [(date, ratio)] and next_ex and pay_date
    (either may be None). status is "paid", "passed" (ex-date passed, payment date unknown),
    "due" (ex-date passed, payment still to come) or "announced" (ex-date still to come).
    """
    pays, splits = data["pays"], data["splits"]
    next_ex, pay_date = data.get("next_ex"), data.get("pay_date")
    out = []
    for ex, per_share in pays:
        if ex > today:
            continue
        shares = shares_on(ex, quantity, trades, splits, since)
        if shares <= NOISE:
            continue
        # The payment date that Yahoo sends belongs to the dividend with the matching ex-date only.
        pay = pay_date if pay_date and next_ex and abs((next_ex - ex).days) <= 3 and pay_date >= ex else None
        was = factor(splits, ex)
        out.append({"ex": ex, "pay": pay, "shares": shares / was, "per_share": per_share * was, "amount": shares * per_share,
                    "status": "passed" if not pay else "due" if pay > today else "paid", "estimated": False})
    if next_ex and next_ex > today and pays and quantity > NOISE:
        # The new amount is not sent. The estimate is the one paid at the same time last year, or else the latest.
        before = [v for day, v in pays if abs((next_ex - day).days - 365) <= 30]
        per_share = before[-1] if before else pays[-1][1]
        out.append({"ex": next_ex, "pay": pay_date if pay_date and pay_date >= next_ex else None, "shares": quantity, "per_share": per_share,
                    "amount": quantity * per_share, "status": "announced", "estimated": True})
    return out
