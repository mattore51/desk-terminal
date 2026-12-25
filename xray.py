"""Look inside the portfolio: what every fund really holds, from the issuers' own data."""
import io
import json
import re
import time
import zipfile
from pathlib import Path

import requests
import yfinance as yf
from lxml import etree

AGENT = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

FUNDS = {  # Yahoo symbol: (issuer, reference)
    "SPYL.DE": ("spdr", "spyl-gy"), "XDEV.DE": ("xtrackers", "IE00BL25JM42"), "PRAM.DE": ("amundi", "LU2300295123"),
    "QUTM.DE": ("vaneck", "quantum-computing-etf"), "NUKL.DE": ("vaneck", "nuclear-etf"), "JEDI.DE": ("vaneck", "space-etf"),
    "DFND.PA": ("ishares", "334464"), "4COP.DE": ("globalx", "copx"), "BTEC.L": ("ishares", "291450"),
}
# Popular UCITS funds by name, so that the same fund is recognised on every exchange.
BY_NAME = {
    "ishares core msci world": ("ishares", "251882"), "ishares core s&p 500": ("ishares", "253743"), "ishares core msci em imi": ("ishares", "264659"),
    "ishares nasdaq 100": ("ishares", "253741"), "ishares msci all country world": ("ishares", "251850"), "ishares msci acwi": ("ishares", "251850"),
    "xtrackers msci world": ("xtrackers", "IE00BJ0KDQ92"), "xtrackers msci world information technology": ("xtrackers", "IE00BM67HT60"),
    "xtrackers msci emerging markets": ("xtrackers", "IE00BTJRMP35"), "xtrackers msci world momentum": ("xtrackers", "IE00BL25JP72"),
    "xtrackers msci world quality": ("xtrackers", "IE00BL25JL35"), "amundi prime all country world": ("amundi", "IE0003XJA0J9"),
    "spdr msci all country world": ("spdr", "spyy-gy"), "spdr msci all country world investable market": ("spdr", "spyi-gy"), "spdr msci world": ("spdr", "sppw-gy"),
    "spdr s&p 500": ("spdr", "spy5-gy"), "vaneck defense": ("vaneck", "defense-etf"), "vaneck semiconductor": ("vaneck", "semiconductor-etf"),
    "vaneck morningstar developed markets dividend leaders": ("vaneck", "dividend-etf"),
}
ISSUERS = {"spdr": "State Street", "xtrackers": "DWS Xtrackers", "amundi": "Amundi", "vaneck": "VanEck", "ishares": "iShares", "globalx": "Global X"}
ASSETS = {  # things that are not companies: (name, asset class)
    "XGDU.DE": ("Gold", "Precious metals"), "8PSB.DE": ("Silver", "Precious metals"), "BTC-EUR": ("Bitcoin", "Crypto"), "XRP-EUR": ("XRP", "Crypto"),
    "GB00BLD4ZL17.SG": ("Bitcoin", "Crypto"), "CH1209763130.SG": ("Ethereum", "Crypto"),
}
METALS = {"gold": "Gold", "silver": "Silver", "platinum": "Platinum", "palladium": "Palladium"}
COINS = {"bitcoin": "Bitcoin", "ethereum": "Ethereum", "solana": "Solana", "xrp": "XRP", "cardano": "Cardano"}
WRAPPER = re.compile(r"\b(physical|physisch|physically|etc|etp|etn|bullion|securities)\b")


ISIN_LIKE = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9](\.[A-Z]{1,3})?")
CODES = {"Bitcoin": "BTC", "Ethereum": "ETH", "Solana": "SOL", "XRP": "XRP", "Cardano": "ADA", "Gold": "GOLD", "Silver": "SILVER", "Platinum": "PLATINUM", "Palladium": "PALLADIUM"}


def stand_in(symbol, name, underlying=None):
    """The code of what an ISIN-only security follows, marked with an asterisk, or None."""
    if not ISIN_LIKE.fullmatch(symbol):
        return None
    if underlying and not ISIN_LIKE.fullmatch(underlying):
        return re.split(r"[.\-=]", underlying.lstrip("^"))[0] + "*"
    thing = asset(symbol, name)
    return CODES[thing[0]] + "*" if thing and thing[0] in CODES else None


MONEY_MARKET = re.compile(r"money.?market|overnight|over\.?rate|\bovni\b|\bliquidity fund|\b(eur|euro|eo|usd|gbp) cash\b|\bcash (eur|euro|usd|gbp)\b")


def asset(symbol, name):
    """(name, asset class) when a position is a metal, a coin or a money market fund rather than a company."""
    if symbol in ASSETS:
        return ASSETS[symbol]
    low = name.lower()
    if MONEY_MARKET.search(low):
        return name, "Money market"
    if WRAPPER.search(low):
        for words, group in ((METALS, "Precious metals"), (COINS, "Crypto")):
            for w, label in words.items():
                if re.search(rf"\b{w}\b", low):
                    return label, group
    return None


def fund_ref(symbol, name):
    """Where to read the full holdings of a fund, or None."""
    if symbol in FUNDS:
        return FUNDS[symbol]
    low = re.sub(r"^state street ", "", name.lower())
    return BY_NAME.get(re.split(r"\s+(?:ucits|etf)\b", low)[0].strip()) if "ucits" in low or "etf" in low else None


YAHOO_SECTORS = {"realestate": "Real Estate", "consumer_cyclical": "Consumer Discretionary", "basic_materials": "Materials", "consumer_defensive": "Consumer Staples", "technology": "Information Technology",
                 "communication_services": "Communication Services", "financial_services": "Financials", "utilities": "Utilities", "industrials": "Industrials", "energy": "Energy", "healthcare": "Health Care"}


def from_yahoo(symbol):
    """For any other fund Yahoo gives the ten largest holdings and the weight of each sector."""
    d = yf.Ticker(symbol).funds_data
    top = d.top_holdings
    rows = [{"name": pretty(r["Name"]), "key": key(r["Name"]), "isin": None, "symbol": s if re.fullmatch(r"[A-Z]{1,5}", str(s)) else None, "weight": float(r["Holding Percent"]) * 100, "sector": None, "country": None}
            for s, r in top.iterrows() if r["Holding Percent"] > 0 and key(r["Name"])]
    if not rows:
        raise ValueError(f"{symbol}: Yahoo has no holdings")
    return {"date": None, "issuer": "Yahoo Finance, ten largest only", "count": None, "rows": rows,
            "sectors": {YAHOO_SECTORS[k]: v * 100 for k, v in (d.sector_weightings or {}).items() if k in YAHOO_SECTORS and v > 0}}


SECTORS = {"Technology": "Information Technology", "Financial Services": "Financials", "Consumer Cyclical": "Consumer Discretionary", "Consumer Defensive": "Consumer Staples",
           "Healthcare": "Health Care", "Basic Materials": "Materials", "Communication": "Communication Services", "Communications": "Communication Services", "Telecommunications": "Communication Services"}
COUNTRIES = {"US": "United States", "CA": "Canada", "AU": "Australia", "GB": "United Kingdom", "CL": "Chile", "CN": "China", "HK": "Hong Kong", "PE": "Peru", "PL": "Poland", "SE": "Sweden",
             "JP": "Japan", "ZM": "Zambia", "ZA": "South Africa", "ID": "Indonesia", "TR": "Turkey", "DE": "Germany", "MX": "Mexico", "KZ": "Kazakhstan", "CH": "Switzerland", "KR": "South Korea",
             "FI": "Finland", "BR": "Brazil", "IN": "India", "PH": "Philippines", "TW": "Taiwan", "Korea (South)": "South Korea", "Korea": "South Korea", "Korea, Republic of": "South Korea",
             "Republic of Korea": "South Korea", "China (Mainland)": "China", "Taiwan, Province of China": "Taiwan", "Türkiye": "Turkey", "Russian Federation": "Russia",
             "United States of America": "United States", "Hong Kong SAR China": "Hong Kong", "Hong Kong, China": "Hong Kong", "Great Britain": "United Kingdom",
             "JE": "Jersey", "KY": "Cayman Islands", "CY": "Cyprus", "SA": "Saudi Arabia", "Taiwan Region": "Taiwan", "UAE": "United Arab Emirates", "FR": "France", "IT": "Italy", "NL": "Netherlands"}
SUFFIX = re.compile(r"\b(incorporated|inc|corporation|corp|company|co|limited|ltd|plc|nv|n v|sa|s a|ag|se|spa|s p a|asa|ab|oyj|as|kk|holdings?|hldgs?|hldg|group|grp|class [a-c]|cl [a-c]|series [a-c]|"
                    r"adr|ads|gdr|reg|registered|shs?|ord|common stock|the|and|de|cv|c v|npv|pbc|h shares?|p c)\b")
KNOWN = json.loads((Path(__file__).parent / "sectors.json").read_text(encoding="utf-8")) if (Path(__file__).parent / "sectors.json").exists() else {}


TAIL = set("inc incorporated corp corporation company co limited ltd plc nv sa ag se spa asa ab oyj holdings holding group class adr ads common stock ordinary shares s.p.a. n.v.".split())


def key(name):
    """Reduce a company name to something comparable between issuers."""
    s = re.sub(r"[.'’]", "", name.lower())
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\bintl\b", "international", re.sub(r"\btechnology\b|\btech\b", "technologies", s))
    short = re.sub(r"\s+", " ", SUFFIX.sub(" ", s)).strip()
    short = re.sub(r"( (h|[abc]|canada|us|pref|pfd nv))+$", "", short)
    short = re.sub(r"(\w{4,}[^s])s\b", r"\1", short)
    return short or s.strip()


NICE = {"taiwan semiconductor manufac": "Taiwan Semiconductor (TSMC)", "amazoncom": "Amazon", "samsung electronic": "Samsung Electronics"}


def pretty(name):
    if key(name) in NICE:
        return NICE[key(name)]
    if name.upper() == name and len(name) > 5:
        name = re.sub(r"[A-Za-z']+", lambda m: m.group() if len(m.group()) <= 3 and m.group() not in ("INC", "CO", "LTD", "THE", "AND", "OF") else m.group().capitalize(), name)
    return re.sub(r"\s+(Inc|Corp|Corporation|Plc|PLC|Ltd|Limited|Class [A-C]|Co)\.?$", "", name.strip(" *.")).strip(" ,")


def number(v):
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return 0.0


def get(session, url, **kw):
    for attempt in range(3):
        r = session.get(url, timeout=40, **kw)
        if r.ok:
            return r
        time.sleep(1 + attempt)
    r.raise_for_status()


def xlsx_rows(blob):
    """Minimal spreadsheet reader: yields one {column letter: text} per row."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    safe = etree.XMLParser(resolve_entities=False, no_network=True)
    text = []
    if "xl/sharedStrings.xml" in z.namelist():
        text = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in etree.fromstring(z.read("xl/sharedStrings.xml"), safe).iter(NS + "si")]
    sheet = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d*\.xml$", n))[0]
    for row in etree.fromstring(z.read(sheet), safe).iter(NS + "row"):
        out = {}
        for c in row.iter(NS + "c"):
            v = c.find(NS + "v")
            col = re.match("[A-Z]+", c.get("r") or "?")
            if c.get("t") == "inlineStr":
                out[col.group()] = "".join(t.text or "" for t in c.iter(NS + "t"))
            elif v is not None and col:
                out[col.group()] = text[int(v.text)] if c.get("t") == "s" else v.text
        yield out


def table(rows, first):
    """Turn sheet rows into dicts, starting from the header row that contains `first`."""
    head = None
    for r in rows:
        if head is None:
            if first in r.values():
                head = r
        elif r:
            yield {head[k]: v for k, v in r.items() if k in head}


def spdr(s, ref):
    rows = list(xlsx_rows(get(s, f"https://www.ssga.com/library-content/products/fund-data/etfs/emea/holdings-daily-emea-en-{ref}.xlsx").content))
    day = next(r.get("B") for r in rows if r.get("A") == "Holdings As Of:")
    return day, [(r["Security Name"], r.get("ISIN"), number(r.get("Percent of Fund")), r.get("Sector Classification"), r.get("Trade Country Name"))
                 for r in table(rows, "Security Name") if r.get("ISIN") not in (None, "Unassigned") and r.get("Security Name")]


def xtrackers(s, ref):
    rows = list(xlsx_rows(get(s, f"https://etf.dws.com/etfdata/export/GBR/ENG/excel/product/constituent/{ref}/").content))
    return None, [(r["Name"], r.get("ISIN"), number(r.get("Weighting")) * 100, r.get("Industry Classification"), r.get("Country"))
                  for r in table(rows, "Weighting") if str(r.get("Type of Security", "")).startswith("Equit")]


def amundi(s, ref):
    body = {"context": {"countryCode": "FRA", "languageCode": "en", "userProfileName": "RETAIL"}, "productIds": [ref], "productType": "PRODUCT", "characteristics": ["ISIN"],
            "composition": {"compositionFields": ["date", "type", "isin", "name", "weight", "currency", "sector", "countryOfRisk"]}}
    r = s.post("https://www.amundietf.fr/mapi/ProductAPI/getProductsData", json=body, timeout=40)
    r.raise_for_status()
    rows = [x["compositionCharacteristics"] for x in r.json()["products"][0]["composition"]["compositionData"]]
    return rows[0]["date"], [(x["name"], x["isin"], x["weight"] * 100, x["sector"], x["countryOfRisk"]) for x in rows if x["name"] and x["type"] in ("EQUITY_ORDINARY", "PREFERENCE_SHARES", "DEPOSITORY_RECEIPT")]


def vaneck(s, ref):
    page = get(s, f"https://www.vaneck.com/uk/en/investments/{ref}/holdings/").text
    block = re.search(r'<ve-holdingsblock[^>]*data-blockid="(\d+)" data-pageid="(\d+)"', page)
    ticker = re.search(r"<ve-fundticker[^>]*>\s*([^<\s]+)", page)
    d = get(s, "https://www.vaneck.com/Main/HoldingsBlock/GetContent/", params={"blockid": block[1], "pageid": block[2], "ticker": ticker[1], "reactlang": "en", "reactctr": "uk",
                                                                               "epieditmode": "false", "latest": "false", "contextmode": "Default"}).json()["data"]
    return d["AsOfDate"], [(h["HoldingName"], None, number(h["Weight"]), None, h.get("Country")) for h in d["Holdings"] if h.get("AssetClass") == "Stock"]


def ishares(s, ref):
    d = get(s, "https://www.ishares.com/varnish-api/uk-retail01-product-data/product-data/api/v2/get-product-data", params={
        "appSubType": "ISHARES", "appType": "PRODUCT_PAGE", "component": "holdings.all", "locale": "en_GB", "portfolioId": ref, "targetSite": "ishares-uk",
        "userType": "individual", "excludeContent": "true"}).json()["componentsByNameMap"]["holdings"]["containersByNameMap"]["all"]["dataPointsByNameMap"]
    col = lambda k: d[k]["formattedValue"]
    return col("asOfDate"), [(n, i, number(w), g, c) for n, i, w, g, c, a in zip(col("issueName"), col("isin"), col("holdingPercent"), col("sectorName"), col("countryOfRisk"), col("assetClass")) if a == "Equity"]


def globalx(s, ref):
    page = get(s, f"https://globalxetfs.eu/funds/{ref}/").text.replace('\\"', '"')
    rows = {x["ISIN"]: x for x in (json.loads(m) for m in re.findall(r'\{"AS_OF_DATE"[^{}]*"NET_ASSETS"[^{}]*\}', page)) if x.get("ISIN")}
    return max(x["AS_OF_DATE"] for x in rows.values()), [(x["NAME"], x["ISIN"], number(x["NET_ASSETS"]), None, x.get("COUNTRY")) for x in rows.values()]


def fund(symbol, ref=None):
    """All shares in a fund. Weights are % of the fund; whatever is missing to 100 is cash."""
    if not ref:
        return from_yahoo(symbol)
    issuer, ref = ref
    with requests.Session() as s:
        s.headers.update(AGENT)
        day, rows = globals()[issuer](s, ref)
    rows = [{"name": pretty(n), "key": key(n), "isin": i or None, "weight": w, "sector": SECTORS.get(g, g) if g not in ("-", "unknown", "Unassigned", "") else None,
             "country": COUNTRIES.get(c, c) if c not in ("-", "Unassigned", "") else None} for n, i, w, g, c in rows if w > 0 and key(n)]
    total = sum(r["weight"] for r in rows)
    if not 85 < total < 103:
        raise ValueError(f"{symbol}: weights add up to {total:.1f}%")
    return {"date": day, "issuer": ISSUERS[issuer], "count": len(rows), "rows": rows}


def look_up(name, symbol=None):
    """Sector of a company the issuer does not classify."""
    k = key(name)
    if k in KNOWN:
        return KNOWN[k]
    for q in filter(None, (symbol, name)):
        for hit in yf.Search(q, max_results=3, news_count=0).quotes:
            if hit.get("sector"):
                return [SECTORS.get(hit["sector"], hit["sector"]), None]
    return [None, None]
