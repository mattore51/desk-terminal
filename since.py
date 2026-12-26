"""What changed between two snapshots of the portfolio. No network, no database.

A snapshot is {"positions": [...], "trades": [...]}. A position holds platform, symbol,
name, quantity, currency, price (in its own currency, None without a quote), rate (euro for
one unit of that currency) and note. A trade holds platform, symbol, name, date, side,
quantity and euro.

Only the quantity held the whole time counts as a gain or a loss. Money put in or taken out
is reported apart, so a purchase can never look like a gain.
"""
from collections import Counter

SMALL = 0.005  # half a euro cent
NOISE = 1e-6  # rounding left over in quantities


def mark(t):
    return (t["platform"], t["symbol"], t["date"], t["side"], round(t["quantity"], 6))


def new_trades(before, after):
    """Entries that were not there before. Matched by content: importing again renumbers them."""
    old = Counter(mark(t) for t in before)
    out = []
    for t in after:
        if old[mark(t)]:
            old[mark(t)] -= 1
        else:
            out.append(t)
    return out


def removed_trades(before, after):
    return new_trades(after, before)


def compare(before, after, since):
    """`since` is the date (YYYY-MM-DD) of the older snapshot."""
    key = lambda p: (p["platform"], p["symbol"])
    old = {key(p): p for p in before["positions"]}
    new = {key(p): p for p in after["positions"]}
    added, deleted = new_trades(before["trades"], after["trades"]), removed_trades(before["trades"], after["trades"])
    bought, sold, sold_lately = Counter(), Counter(), Counter()
    for t, sign in [(t, 1) for t in added] + [(t, -1) for t in deleted]:
        (bought if t["side"] == "buy" else sold)[key(t)] += sign * t["quantity"]
        if sign > 0 and t["side"] == "sell" and t["date"] >= since:  # an old sale typed in late changes nothing
            sold_lately[key(t)] += t["quantity"]

    symbols, missing, unexplained = {}, [], []
    start = end = move = fx = 0.0
    held_both = counted = 0
    for k in sorted(old.keys() | new.keys()):
        a, b = old.get(k), new.get(k)
        q0, q1 = a["quantity"] if a else 0, b["quantity"] if b else 0
        name = (b or a)["name"]
        other = q1 - q0 - (bought[k] - sold[k])
        # Cash and other holdings ("@1") have no entries: a new balance is money in or out.
        if abs(other) > NOISE * max(1, q0, q1) and not k[1].startswith("@"):
            unexplained.append({"platform": k[0], "symbol": k[1], "name": name, "quantity": other})
        priced = (not a or a["price"] is not None) and (not b or b["price"] is not None)
        if a and b:
            held_both += 1
            priced = priced and a["currency"] == b["currency"]
        if not priced:
            missing.append({"platform": k[0], "symbol": k[1], "name": name})
            continue
        v0 = q0 * a["price"] * a["rate"] if a else 0.0
        v1 = q1 * b["price"] * b["rate"] if b else 0.0
        start += v0
        end += v1
        if not (a and b):
            continue
        counted += 1
        held = min(q1, max(0.0, q0 - sold_lately[k]))
        if held <= 0:
            continue
        change = held * (b["price"] * b["rate"] - a["price"] * a["rate"])
        currency = held * a["price"] * (b["rate"] - a["rate"])
        move += change
        fx += currency
        s = symbols.setdefault(k[1], {"symbol": k[1], "name": name, "eur": 0.0, "fx": 0.0, "base": 0.0, "notes": set()})
        s["eur"] += change
        s["fx"] += currency
        s["base"] += held * a["price"] * a["rate"]
        s["notes"] |= {n for n in (a["note"], b["note"]) if n}

    rows = [{"symbol": s["symbol"], "name": s["name"], "eur": s["eur"], "fx": s["fx"], "price": s["eur"] - s["fx"],
             "pct": s["eur"] / s["base"] * 100 if s["base"] else None, "notes": sorted(s["notes"])} for s in symbols.values()]
    return {
        "start": start, "end": end, "move": move, "fx": fx, "price": move - fx, "flow": end - start - move,
        "pct": move / start * 100 if start else None,
        "up": sorted((r for r in rows if r["eur"] > SMALL), key=lambda r: -r["eur"])[:3],
        "down": sorted((r for r in rows if r["eur"] < -SMALL), key=lambda r: r["eur"])[:3],
        "moved": len(rows), "counted": counted, "held": held_both, "missing": missing,
        "trades": sorted(added, key=lambda t: t["date"], reverse=True), "deleted": deleted, "unexplained": unexplained,
    }
