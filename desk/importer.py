"""Read the files that banks and brokers let you download: CSV, text and Excel.

Nothing here knows a specific bank. The header names are recognised in several languages,
and the user can correct the choice of columns before anything is saved.
"""
import csv
import io
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import date, timedelta
from html.parser import HTMLParser

MAX_BYTES, MAX_ROWS = 8_000_000, 20_000
ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
FIELDS = {  # the first name found wins, so the most precise ones come first
    "date": "data operazione|trade date|tradedate|execution date|data eseguito|datetime|date time|date|data|datum|fecha|fecha operacion|date operation|timestamp|buchungstag|handelstag|ausfuhrungstag|data valuta",
    "type": "tipo operazione|transaction type|buy sell|side|type|operazione|operation|action|typ|tipo|transaktionstyp|transaktion|segno|acquisto vendita|tipo de operacion|causale|direction",
    "isin": "isin|codice isin|isin code|instrument",
    "symbol": "ticker|symbol|simbolo|ticker symbol|symbole|kurzel|codice",
    "name": "name|descrizione|description|strumento|titolo|product|prodotto|produkt|security|security name|company|instrument name|bezeichnung|wertpapier|nome|denominazione|libelle|producto|valor|asset|holding",
    "quantity": "quantita|quantity|shares|no of shares|number of shares|qty|stuck|anzahl|units|pezzi|cantidad|quantite|stuckzahl|quote|nominale|menge|titulos",
    "price": "price|prezzo|price per share|price share|tradeprice|t price|execution price|prezzo eseguito|prezzo unitario|unit price|kurs|ausfuhrungskurs|cours|precio|rate|valore unitario",
    "amount": "importo euro|total eur|value eur|importo eur|controvalore eur|amount eur|betrag eur|amount|importo|total amount|net amount|netcash|total|totale|betrag|controvalore|proceeds|montant|importe|gesamt|value|valore|wert",
    "fee": "fee|fees|commissioni|commissione|commission|comm fee|ibcommission|gebuhr|gebuhren|transaction costs|kosten|provision|frais|comision|spese",
    "currency": "currency|divisa|currencyprimary|valuta|wahrung|devise|moneda|ccy|currency price share",
    "status": "status|stato|state|estado",
    "time": "time|trade time|tradetime|execution time|ora|ora operazione|orario|uhrzeit|heure|hora",
    "account": "account|account number|account id|clientaccountid|conto|numero conto|depot|depotnummer|kontonummer",
    "execution": "execution id|ibexecid|exec id|trade id|tradeid|transaction id|transactionid",
    "ref": "riferimento ordine|order id|orderid|order reference|reference|ordine|auftragsnummer",
    "class": "asset class|assetclass|asset type|assettype|asset category|categoria|tipo strumento",
    "cost": "valore di carico|cost basis|costbasismoney|book cost|book value|total cost|invested|investito|valore carico|controvalore di carico|einstandswert|kaufwert|costo|cost|costo totale|amount invested",
    "average": "prezzo medio|average price|avg price|average cost|avg cost|prezzo di carico|prezzo medio di carico|costbasisprice|durchschnittskurs|einstandskurs|kaufkurs|average buy price|buy price|pmc|prix de revient|precio medio",
    "value": "valore attuale|market value|current value|valore di mercato|marktwert|positionvalue|controvalore di mercato|valore corrente|kurswert",
}
NAMES = {f: s.split("|") for f, s in FIELDS.items()}
LABELS = {"date": "Date", "type": "Purchase or sale", "isin": "ISIN", "symbol": "Symbol", "name": "Name", "quantity": "Quantity", "price": "Price", "amount": "Total amount",
          "fee": "Fees", "currency": "Currency",
          "time": "Time", "account": "Account", "execution": "Execution ID", "ref": "Order reference", "cost": "Total paid", "average": "Average price paid", "value": "Value now"}
SELL = re.compile(r"\b(sell|sold|sale|vendita|vend\w*|verkauf\w*|venta|vente|slv|s)\b")
BUY = re.compile(r"\b(buy|bought|purchase|acquisto|acq\w*|kauf\w*|compra|achat|savings plan|saving\w*|sparplan\w*|pac|piano di accumulo|round up|saveback|bot|b)\b")
FEE = re.compile(r"\b(commission\w*|fee|fees|gebuhr\w*|spese|provision\w*)\b")
FUTURE = re.compile(r"\b(fut|future|futures)\b|\b(e )?(micro|mini)\b.*\b[a-z]{3}\d{2}$")
DEAD = re.compile(r"cancel|reject|expire|pending|annull|rifiut|scadut|storni|abgelehnt|offen|in attesa|failed")


class Unreadable(ValueError):
    """A problem that the user can understand and solve."""


# ---------------------------------------------------------------- files to rows

def plain(s):
    s = unicodedata.normalize("NFKD", str(s).replace("€", " eur ").replace("ß", "ss"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def from_xlsx(data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if sum(i.file_size for i in z.infolist()) > 150_000_000:
            raise Unreadable("This Excel file is too large.")
        names = set(z.namelist())
        tag = lambda e: e.tag.rpartition("}")[2]
        text = lambda e: "".join(t.text or "" for t in e.iter() if tag(t) == "t")
        shared = [text(e) for e in ET.fromstring(z.read("xl/sharedStrings.xml")) if tag(e) == "si"] if "xl/sharedStrings.xml" in names else []
        sheets = []
        for n in sorted((n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n)), key=lambda n: (len(n), n))[:20]:
            rows = []
            for r in (e for e in ET.fromstring(z.read(n)).iter() if tag(e) == "row"):
                row = []
                for c in (e for e in r if tag(e) == "c"):
                    letters = re.match(r"[A-Z]*", c.get("r") or "").group()
                    at = 0
                    for ch in letters:
                        at = at * 26 + ord(ch) - 64
                    at = at - 1 if letters else len(row)
                    if at > 200:
                        continue
                    row += [""] * (at - len(row))
                    v, kind = next((e.text for e in c if tag(e) == "v"), None), c.get("t")
                    if kind == "s":
                        v = shared[int(v)]
                    elif kind == "inlineStr":
                        v = text(c)
                    elif kind in (None, "n") and v not in (None, ""):
                        v = float(v)
                    row.append("" if v is None or kind == "e" else v)
                rows.append(row)
                if len(rows) > MAX_ROWS:
                    raise Unreadable("This file has too many rows.")
            sheets.append(rows)
        return sheets
    except Unreadable:
        raise
    except Exception:
        raise Unreadable("This Excel file cannot be read. Open it, save it again as .xlsx or CSV, and try that one.")


class Tables(HTMLParser):
    """Some banks call a web page .xls."""

    def __init__(self):
        super().__init__()
        self.rows, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.rows:
            self.rows[-1].append(" ".join("".join(self.cell).split()))
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def tables(data):
    """Every table found in the file, as rows of texts and numbers."""
    if len(data) > MAX_BYTES:
        raise Unreadable("The file is larger than 8 MB. Export a shorter period.")
    if data[:4] == b"PK\x03\x04":
        return from_xlsx(data)
    if data[:4] == b"\xd0\xcf\x11\xe0":
        raise Unreadable("This is the old Excel format. Open it, save it as .xlsx or CSV, and try that one.")
    if data[:4] == b"%PDF":
        raise Unreadable("PDF files cannot be read. Look for CSV or Excel among the download options of your bank.")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", "replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
    if re.search(r"<table|<tr[ >]", text[:20000], re.I):
        t = Tables()
        t.feed(text)
        return [t.rows[:MAX_ROWS]]
    if text.count("\n") > MAX_ROWS:
        raise Unreadable("This file has too many rows.")
    found = []
    for d in ";\t,|":
        try:
            rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=d))
        except csv.Error:
            continue
        if any(len(r) > 1 for r in rows):
            found.append(rows)
    if not found:
        raise Unreadable("No columns were found in this file. It must be a table, one operation or one position for each row.")
    return found


def guess(row):
    """Which column holds what, from the names in a header row."""
    cells = [plain(c) if isinstance(c, str) else "" for c in row]
    short = [re.sub(r"^(in )?(eur|usd) | (in )?(eur|usd|local currency)$", "", c) for c in cells]
    found = {}
    for f, names in NAMES.items():
        for n in names:
            at = next((i for i, c in enumerate(cells) if c == n and i not in found.values()), None)
            if at is None:
                at = next((i for i, c in enumerate(short) if c == n and i not in found.values()), None)
            if at is not None:
                found[f] = at
                break
    if "date" not in found:  # "Run Date", "Settlement date", "Data regolamento"
        at = next((i for i, c in enumerate(cells) if i not in found.values() and {"date", "data", "datum", "fecha", "datetime"} & set(c.split())), None)
        if at is not None:
            found["date"] = at
    return found


def locate(sheets):
    """The most convincing table: (rows after the header, header, columns)."""
    best = (-1, None)
    for rows in sheets:
        for i, row in enumerate(rows[:60]):
            m = guess(row)
            score = len(m) + 3 * ("quantity" in m) + 2 * bool({"isin", "symbol", "name"} & set(m))
            if score > best[0]:
                best = (score, (rows[i + 1:], row, m))
    if best[0] >= 2:
        return best[1]
    for rows in sheets:  # unknown names: let the user say what the columns are
        for i, row in enumerate(rows):
            if sum(c not in ("", None) for c in row) >= 3:
                return rows[i + 1:], row, {}
    raise Unreadable("No table was found in this file.")


# ---------------------------------------------------------------- texts to values

def comma_decimals(texts):
    """True when 1.234,56 is the way this file writes numbers."""
    votes = Counter()
    for t in texts:
        t = re.sub(r"[^\d.,]", "", t)
        c, p = t.rfind(","), t.rfind(".")
        if c >= 0 and p >= 0:
            votes[c > p] += 5
        elif c >= 0 and (t.count(",") > 1 or len(t) - c == 4 and t[0] != "0"):
            votes[False] += t.count(",") > 1
        elif c >= 0:
            votes[True] += 2
        elif p >= 0 and t.count(".") > 1:
            votes[True] += 1
        elif p >= 0 and (len(t) - p != 4 or t[0] == "0"):
            votes[False] += 2
    return votes[True] > votes[False]


def number(v, comma):
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v or "").strip().replace("\u2212", "-").replace("'", "")
    minus = t.startswith("(") and t.endswith(")") or t.endswith("-")
    t = re.sub(r"[^\d.,\-eE]", "", re.sub(r"[A-Za-z]{2,}", "", t)).strip("-" if minus else "")
    t = t.replace(".", "").replace(",", ".") if comma else t.replace(",", "")
    try:
        return -abs(float(t)) if minus else float(t)
    except ValueError:
        return None


MONTHS = {m: i % 12 + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec gen feb mar apr mag giu lug ago set ott nov dic jan feb mar apr mai jun jul aug sep okt nov dez".split())}


def day(v, month_first):
    try:
        if isinstance(v, (int, float)):
            return date(1899, 12, 30) + timedelta(days=int(v)) if 20000 < v < 80000 else None
        t = str(v or "").strip()
        if m := re.match(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t) or re.match(r"(20\d\d)(\d\d)(\d\d)(?!\d)", t):
            return date(*map(int, m.groups()))
        if m := re.match(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)", t):
            a, b, y = map(int, m.groups())
            return date(y + 2000 if y < 100 else y, a if month_first else b, b if month_first else a)
        if m := re.match(r"(\d{1,2})[ .-]+([a-z]{3})[a-z]*[ .,-]+(\d{4}|\d{2})", plain_keep(t)):
            y = int(m[3])
            return date(y + 2000 if y < 100 else y, MONTHS[m[2]], int(m[1]))
        if m := re.match(r"([a-z]{3})[a-z]*[ .]+(\d{1,2})[ ,]+(\d{4})", plain_keep(t)):
            return date(int(m[3]), MONTHS[m[1]], int(m[2]))
    except (ValueError, KeyError):
        pass
    return None


def clock(v, other=""):
    """The time of an operation as HH:MM or HH:MM:SS, from the date cell or a column of its own. Midnight means unknown."""
    for x in (other, v):
        if isinstance(x, float) and x % 1:  # an Excel date or time
            n = round(x % 1 * 86400)
            x = f"{n // 3600:02}:{n // 60 % 60:02}:{n % 60:02}"
        if m := re.search(r"(?<![\d.,])([01]?\d|2[0-3]):([0-5]\d)(:[0-5]\d)?|^20\d{6}[;, T]([01]\d|2[0-3])([0-5]\d)([0-5]\d)", str(x or "")):
            t = f"{int(m[1]):02}:{m[2]}{m[3] or ''}" if m[1] else f"{m[4]}:{m[5]}:{m[6]}"
            if t.strip("0:"):
                return t
    return ""


def plain_keep(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).lower()


def american(texts):
    """True when the month comes first. Undecided files are read day first."""
    first = second = 0
    for t in texts:
        if m := re.match(r"\s*(\d{1,2})[-/.](\d{1,2})[-/.]\d{2}", str(t)):
            first, second = max(first, int(m[1])), max(second, int(m[2]))
    return second > 12 >= first


# ---------------------------------------------------------------- rows to entries

def parse(data, columns=None, month_first=None):
    """Read a file. Returns what was understood, without touching anything."""
    rows, header, found = locate(tables(data))
    width = max([len(header)] + [len(r) for r in rows[:200]])
    if columns is not None:
        found = {f: int(i) for f, i in columns.items() if f in NAMES and 0 <= int(i) < width}
    get = lambda r, f: r[found[f]] if f in found and found[f] < len(r) else ""
    numeric = [f for f in ("quantity", "price", "amount", "fee", "cost", "average", "value") if f in found]
    comma = comma_decimals([v for r in rows for f in numeric if isinstance(v := get(r, f), str) and v])
    if month_first is None:
        month_first = american([get(r, "date") for r in rows])
    holdings = "date" not in found
    in_euro = lambda f: f in found and bool(re.search(r"\b(eur|euro)\b", plain(header[found[f]])) if found[f] < len(header) else False)
    skipped, entries, fees = Counter(), [], []
    trades = holdings and any(SELL.search(k) or BUY.search(k) for k in (plain(get(r, "type")) for r in rows))  # purchases need their date
    if trades or "quantity" not in found or not {"isin", "symbol", "name"} & set(found):
        return {"kind": None, "entries": [], "skipped": {}, "header": header, "rows": rows, "columns": found, "month_first": month_first}
    for r in rows:
        if not any(c not in ("", None) for c in r):
            continue
        qty = number(get(r, "quantity"), comma)
        text = lambda f: re.sub(r"\.0$", "", str(get(r, f) or "").strip())
        isin, symbol, name = text("isin").upper(), text("symbol").upper(), text("name")
        if not ISIN.match(isin):
            isin = symbol if ISIN.match(symbol) else ""
        if ISIN.match(symbol):
            symbol = ""
        if not (isin or symbol or name):
            skipped["Rows without a company or fund, such as deposits and totals"] += 1
            continue
        kind, currency = plain(get(r, "type")), text("currency").upper()
        currency = currency if re.fullmatch(r"[A-Z]{3}", currency) else "EUR"
        amount, price, fee = (number(get(r, f), comma) for f in ("amount", "price", "fee"))
        e = {"isin": isin, "symbol": symbol, "name": name or symbol or isin, "class": plain(get(r, "class")), "currency": currency,
             "ref": text("ref") or text("execution"),  # joins a fee to its operation
             "uid": text("execution") or text("ref"),  # tells one execution from another
             "account": text("account"), "time": clock(get(r, "date"), get(r, "time")), "fee": abs(fee or 0)}
        if holdings:
            if not qty or qty < 0:
                skipped["Positions with no quantity"] += 1
                continue
            cost, average, value = (number(get(r, f), comma) for f in ("cost", "average", "value"))
            value = value or amount
            unit = "EUR" if in_euro("cost") else currency
            if cost and average and currency != "EUR" and abs(average * qty / cost - 1) > 0.005:
                unit = "EUR"  # the average is in the currency of the listing, the total is already in euro
            if not cost and average:
                cost, unit = average * qty, "EUR" if in_euro("average") else currency
            now = value / qty if value else price
            guessed = not cost
            if guessed and not now:
                skipped["Positions without a cost or a value"] += 1
                continue
            entries.append({**e, "side": "hold", "quantity": qty, "amount": abs(cost or now * qty), "currency": unit, "price": now, "guessed": guessed, "date": None})
            continue
        when = day(get(r, "date"), month_first)
        if DEAD.search(plain(get(r, "status"))):
            skipped["Cancelled or pending orders"] += 1
            continue
        side = "sell" if SELL.search(kind) else "buy" if BUY.search(kind) else None
        if side is None and FEE.search(kind) and amount:
            fees.append((e["ref"], isin or symbol or name, when, abs(amount)))
            continue
        if kind and side is None:
            skipped[f"Other operations: {str(get(r, 'type')).strip()[:40]}"] += 1
            continue
        if FUTURE.search(plain(name)) or "future" in e["class"]:
            skipped["Futures, which work on margin"] += 1
            continue
        if not qty or not when:
            skipped["Rows without a quantity or a date"] += 1
            continue
        if side is None:
            side = "sell" if qty < 0 or amount and amount > 0 and any((number(get(x, "amount"), comma) or 0) < 0 for x in rows) else "buy"
        qty = abs(qty)
        euro = in_euro("amount")
        if amount:
            total = abs(amount)
            if fee and price and abs(price * qty / total - 1) < 0.002:  # the total leaves the fee out
                total += abs(fee) if side == "buy" else -abs(fee)
        elif price:
            total = abs(price) * qty + (abs(fee or 0) if side == "buy" else -abs(fee or 0))
        else:
            skipped["Operations without a price or an amount"] += 1
            continue
        entries.append({**e, "side": side, "quantity": qty, "amount": total, "currency": "EUR" if amount and euro else currency, "price": total / qty, "date": when, "guessed": False})
    joined = 0
    for ref, key, when, amount in fees:  # brokers that write the fee on a row of its own
        hit = next((e for e in entries if (e["isin"] or e["symbol"] or e["name"]) == key and (e["ref"] == ref if ref else e["date"] == when)), None)
        if hit:
            hit["amount"] = max(0.0, hit["amount"] + (amount if hit["side"] == "buy" else -amount))
            joined += 1
        elif not any(FUTURE.search(plain(str(get(r, "name")))) and str(get(r, "ref" if "ref" in found else "execution") or "").strip() == ref for r in rows):
            skipped["Fees without their operation"] += 1
    entries.sort(key=lambda e: (e["date"] or date.min, e["side"] == "sell"))
    return {"kind": "holdings" if holdings else "operations", "entries": entries, "skipped": dict(skipped), "header": header, "rows": rows, "columns": found,
            "month_first": month_first, "fees": joined}


def compare(e, euro, old):
    """Is an operation of a file one that is already saved? Both have the same broker, symbol, day, side and quantity.

    `old` is the saved one. Returns None when they are certainly different, otherwise (rank, state, suggestion, reason),
    where the lowest rank is the best match.
    """
    if e["account"] and old["account"] and e["account"] != old["account"]:
        return None
    other_currency = e["currency"] != old["currency"]
    gap = abs(euro - old["euro"]) if other_currency else abs(e["amount"] - old["amount"])
    same_total = not other_currency and gap <= 0.011
    a, b = e["time"], old["time"]
    n = min(len(a), len(b))  # one file may leave the seconds out
    same_time = bool(n) and a[:n] == b[:n]
    other_time = bool(n) and not same_time
    if e["uid"] and old["ref"]:
        if e["uid"] != old["ref"]:  # two executions, unless the broker numbers them differently in another export
            return (4, "maybe", "keep", "Same total, but another reference.") if same_total and not other_time else None
        if same_total and not other_time:
            return 0, "same", "skip", "Same reference and total."
        if same_total:
            return 3, "maybe", "keep", "Same reference and total, but another time."
        return 3, "maybe", "keep", "Same reference but another total: it can be another part of the same order."
    if other_time:
        return 3, "maybe", "keep", "Executed at another time."
    if same_total:
        return (1, "same", "skip", "Same time and total.") if same_time else (2, "maybe", "skip", "Same day, quantity and total. One of the two has no reference or time.")
    if other_currency and gap <= 0.02 * max(euro, old["euro"]):
        return 2, "maybe", "skip", "Saved in another currency, with about the same value in euro."
    if not other_currency and e["fee"] and gap <= e["fee"] + 0.011:
        return 2, "maybe", "skip", "The totals differ only by the fee."
    return 3, "maybe", "keep", "Same day and quantity, but another total."


def key(e):
    return e["isin"] or e["symbol"] or plain(e["name"])


def crypto(e):
    """The Yahoo symbol of a coin, when the file says that it is one."""
    m = re.match(r"^XF000([A-Z]{2,6})\d+$", e["isin"])
    if m:
        return m[1].rstrip("0") + "-EUR"
    if "crypto" in e["class"] or "krypto" in e["class"]:
        return f"{e['symbol']}-EUR" if re.fullmatch(r"[A-Z0-9]{2,8}", e["symbol"]) else None
    return None
