"""Read the four portfolio CSVs from a single GitHub revision. No database writes."""
import csv
import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


class Refused(Exception):
    """Only fixed, user-facing messages may cross the native boundary."""


def require(ok):
    if not ok:
        raise Refused("Incomplete or inconsistent portfolio. Check all four CSVs and their totals.")


def records(raw, required):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff"), newline=""), strict=True)
    fields = reader.fieldnames or []
    require(len(fields) == len(set(fields)) and set(required.split()) <= set(fields))
    rows = list(reader)
    require(len(rows) <= 15000)
    for row in rows:
        require(None not in row and all(v is not None and len(v) <= 300 for v in row.values()))
        require(row["broker"].strip() == row["broker"] and row["broker"])
        for field in ("broker", "name"):
            require(not re.search(r'[<>\x00-\x1f]', row.get(field, "")))
    return rows


def number(value):
    require(re.fullmatch(r"-?\d{1,13}(?:\.\d{1,15})?", value))
    return Decimal(value)


def cents(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def key(row):
    isin = row["isin"]
    require(row["name"] and (not isin or re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", isin)))
    return row["broker"], isin or row["name"]


def parse(files, known, lookup):
    positions = records(files["positions"], "broker name isin category quantity invested_eur quantity_checked_on last_price_eur price_date")
    trades = records(files["transactions"], "broker date name isin side type quantity total_eur")
    results = records(files["closed_positions"], "broker name isin result_eur sold_on quantity")
    summary = records(files["summary"], "broker invested_eur closed_pnl_eur cash_eur")
    totals = {r["broker"]: r for r in summary}
    require(len(summary) == len(totals) and "Total" in totals)
    brokers = sorted(set(totals) - {"Total"})
    require(0 < len(brokers) <= 50 and trades)
    require(all(r["broker"] in brokers for r in positions + trades + results))
    dates, symbols = {}, {}
    counts, basis, sold, gain = (defaultdict(Decimal) for _ in range(4))
    data = {k: [] for k in ("positions", "trades", "holdings", "watchlist", "alerts", "isins", "holding_since")}
    ledger = []
    for r in sorted(trades, key=lambda x: x["date"]):
        k = key(r)
        q, amount = number(r["quantity"]), number(r["total_eur"])
        require(q > 0 and r["side"] in ("Buy", "Sell"))
        if r["side"] == "Buy":
            require(amount >= 0)
            counts[k] += q
            basis[k] += amount
            cost = amount
        else:
            require(counts[k] >= q)
            cost = basis[k] if q == counts[k] else basis[k] * q / counts[k]
            counts[k] -= q
            basis[k] -= cost
            sold[k] += q
            gain[k] += amount - cost
        if r["date"]:
            date.fromisoformat(r["date"])
            ledger.append((r, q, amount, cost))
        else:
            require(r["type"] == "Opening balance" and r["side"] == "Buy")

    invested, realised = defaultdict(Decimal), defaultdict(Decimal)
    seen = set()
    for r in positions:
        k = key(r)
        b, code = k
        require(k not in seen and counts[k] == number(r["quantity"]) > 0 and cents(basis[k]) == number(r["invested_eur"]))
        seen.add(k)
        invested[b] += basis[k]
        checked = date.fromisoformat(r["quantity_checked_on"]).isoformat()
        require(dates.setdefault(b, checked) == checked)
        isin = r["isin"]
        symbol = known.get(isin) or r.get("symbol")
        if not symbol and not isin and r["category"].lower() == "crypto":
            coin = {"bitcoin": "BTC", "ethereum": "ETH"}.get(code.lower(), code.upper())
            if re.fullmatch("[A-Z0-9]{2,9}", coin):
                symbol = coin + "-EUR"
        if not symbol and isin:
            symbol = lookup(isin)
        manual = not symbol
        symbol = symbol or code
        require(re.fullmatch(r"[A-Z0-9][A-Z0-9.=-]{0,19}", symbol) and symbols.setdefault(code, symbol) == symbol)
        if manual:
            require(number(r["last_price_eur"]) > 0)
            date.fromisoformat(r["price_date"])
        data["positions"].append(dict(platform=b, name=r["name"], symbol=symbol, quantity=float(counts[k]),
                                      cost_eur=float(basis[k]), manual_price_eur=float(r["last_price_eur"]) if manual else None,
                                      manual_date=r["price_date"] if manual else None))
        if isin and not manual and isin not in known:
            known[isin] = symbol
            data["isins"].append(dict(isin=isin, symbol=symbol))
    require(seen == {k for k in counts if counts[k]})
    for i, (r, q, amount, cost) in enumerate(ledger, 1):
        b, code = key(r)
        symbol = symbols.get(code) or known.get(code) or code
        require(re.fullmatch(r"[A-Z0-9][A-Z0-9.=-]{0,19}", symbol))
        data["trades"].append(dict(id=i, platform=b, name=r["name"], symbol=symbol, date=r["date"],
                                   side=r["side"].lower(), quantity=float(q), cost_eur=float(cost),
                                   amount_eur=float(amount), amount=float(amount), currency="EUR"))

    def holding(broker, name, kind, value, updated):
        data["holdings"].append(dict(id=len(data["holdings"]) + 1, platform=broker, name=name, kind=kind,
                                     currency="EUR", amount=float(value), cost_eur=float(value), updated=updated))

    matched, proceeds = defaultdict(Decimal), defaultdict(Decimal)
    for r in results:
        k = key(r)
        b = k[0]
        amount = number(r["result_eur"])
        if k in sold:
            matched[k] += number(r["quantity"])
            proceeds[k] += amount
        else:
            # Result-only rows (such as futures) must not duplicate a sale.
            require(not r.get("paid_eur") and not r.get("received_eur"))
            realised[b] += amount
            holding(b, r["name"], "closed", amount, r["sold_on"] or dates.get(b))
    require(matched == sold)
    for k in sold:
        require(abs(proceeds[k] - gain[k]) <= Decimal("0.01"))
        realised[k[0]] += gain[k]
    cash = {}
    for b in brokers:
        cash[b] = number(totals[b]["cash_eur"])
        require(cash[b] >= 0)
        holding(b, "Cash", "cash", cash[b], dates.get(b))
    for b, row in totals.items():
        for values, field in ((cash, "cash_eur"), (invested, "invested_eur"), (realised, "closed_pnl_eur")):
            value = sum(values.values(), Decimal(0)) if b == "Total" else values[b]
            require(cents(value) == number(row[field]))
    return brokers, data
