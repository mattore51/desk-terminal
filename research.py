"""Research sources: topic news, news search, SEC full text, screener, heat map, big holders."""
import re
import time
from calendar import timegm
from datetime import date, timedelta
from urllib.parse import quote_plus

import feedparser
import pandas as pd
import requests
import yfinance as yf
from yfinance import EquityQuery as Q

UA = {"User-Agent": "Mozilla/5.0 (Desk Terminal personal reader)"}
GOOGLE = "https://news.google.com/rss/search?q={}&hl=en-US&gl=US&ceid=US:en"

DOW = "https://feeds.content.dowjones.io/public/rss/"
# id: (name, group, [(topic, address), ...]). Every one can be switched off from the NEWS page.
SOURCES = {
    "wsj": ("The Wall Street Journal", "major", [("Markets", DOW + "RSSMarketsMain"), ("Companies", DOW + "WSJcomUSBusiness")]),
    "ft": ("Financial Times", "major", [("Markets", "https://www.ft.com/markets?format=rss"), ("Companies", "https://www.ft.com/companies?format=rss")]),
    "bloomberg": ("Bloomberg", "major", [("Markets", "https://feeds.bloomberg.com/markets/news.rss"), ("Companies", "https://feeds.bloomberg.com/technology/news.rss")]),
    "reuters": ("Reuters", "major", [("Markets", GOOGLE.format(quote_plus("site:reuters.com (markets OR stocks OR economy) when:1d")))]),
    "cnbc": ("CNBC", "major", [("Markets", GOOGLE.format(quote_plus("site:cnbc.com (stocks OR markets OR economy) when:1d")))]),
    "nyt": ("The New York Times", "major", [("Companies", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"), ("Economy", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml")]),
    "economist": ("The Economist", "major", [("Economy", "https://www.economist.com/finance-and-economics/rss.xml")]),
    "guardian": ("The Guardian", "major", [("Companies", "https://www.theguardian.com/uk/business/rss")]),
    "bbc": ("BBC Business", "major", [("Companies", "https://feeds.bbci.co.uk/news/business/rss.xml")]),
    "marketwatch": ("MarketWatch", "major", [("Markets", DOW + "mw_topstories"), ("Markets", DOW + "mw_realtimeheadlines")]),
    "ibd": ("Investor's Business Daily", "major", [("Markets", "https://www.investors.com/feed/")]),
    "fortune": ("Fortune", "major", [("Companies", "https://fortune.com/feed/")]),
    "fed": ("Federal Reserve", "official", [("Economy", "https://www.federalreserve.gov/feeds/press_all.xml")]),
    "ecb": ("European Central Bank", "official", [("Economy", "https://www.ecb.europa.eu/rss/press.html")]),
    "secnews": ("SEC announcements", "official", [("Economy", "https://www.sec.gov/news/pressreleases.rss")]),
    "sole": ("Il Sole 24 Ore", "italy", [("Italy", "https://www.ilsole24ore.com/rss/finanza.xml"), ("Italy", "https://www.ilsole24ore.com/rss/economia.xml")]),
    "ansa": ("ANSA Economia", "italy", [("Italy", "https://www.ansa.it/sito/notizie/economia/economia_rss.xml")]),
    "finanzaonline": ("FinanzaOnline", "italy", [("Italy", "https://www.finanzaonline.com/feed")]),
    "money": ("Money.it", "italy", [("Italy", "https://www.money.it/spip.php?page=backend")]),
    "googleit": ("Google News Italia", "italy", [("Italy", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=it&gl=IT&ceid=IT:it")]),
    "yahoo": ("Yahoo Finance (news on your shares)", "other", []),
    "google": ("Google News (mixed publishers)", "other", [("Deals", GOOGLE.format(quote_plus("(merger OR acquisition OR takeover OR conglomerate OR spin-off) stock when:2d"))),
                                                          ("Economy", GOOGLE.format(quote_plus("(inflation OR \"interest rates\" OR \"central bank\" OR tariffs) economy when:1d")))]),
    "prnewswire": ("PR Newswire (company statements)", "other", [("Deals", "https://www.prnewswire.com/rss/financial-services-latest-news/acquisitions-mergers-and-takeovers-list.rss")]),
    "investing": ("Investing.com", "other", [("Markets", "https://www.investing.com/rss/news_25.rss")]),
    "seekingalpha": ("Seeking Alpha", "other", [("Companies", "https://seekingalpha.com/market_currents.xml")]),
    "benzinga": ("Benzinga", "other", [("Companies", "https://www.benzinga.com/feed")]),
    "insider": ("Business Insider", "other", [("Companies", "https://feeds.businessinsider.com/custom/all")]),
    "investinglive": ("investingLive", "other", [("Markets", "https://investinglive.com/feed/")]),
    "fool": ("The Motley Fool", "other", [("Companies", "https://www.fool.com/a/feeds/foolwatch?format=rss2&id=foolwatch&apikey=foolwatch-feed")]),
    "marketbeat": ("MarketBeat", "other", [("Companies", "https://www.marketbeat.com/feed/")]),
    "investorplace": ("InvestorPlace", "other", [("Companies", "https://investorplace.com/feed/")]),
    "wall247": ("24/7 Wall St.", "other", [("Companies", "https://247wallst.com/feed/")]),
    "zerohedge": ("ZeroHedge", "other", [("Markets", "https://cms.zerohedge.com/fullrss2.xml")]),
    "wolfstreet": ("Wolf Street", "other", [("Economy", "https://wolfstreet.com/feed/")]),
    "stockhead": ("Stockhead (Australia)", "other", [("Markets", "https://stockhead.com.au/feed/")]),
    "oilprice": ("OilPrice.com", "other", [("Commodities", "https://oilprice.com/rss/main")]),
    "mining": ("Mining.com", "other", [("Commodities", "https://www.mining.com/feed/")]),
    "cointelegraph": ("Cointelegraph", "other", [("Crypto", "https://cointelegraph.com/rss")]),
    "decrypt": ("Decrypt", "other", [("Crypto", "https://decrypt.co/feed")]),
    "finbold": ("Finbold", "other", [("Crypto", "https://finbold.com/feed/")]),
    "washingtonpost": ("The Washington Post", "major", [("Companies", "https://feeds.washingtonpost.com/rss/business")]),
    "sky": ("Sky News", "major", [("Companies", "https://feeds.skynews.com/feeds/rss/business.xml")]),
    "scmp": ("South China Morning Post", "major", [("Markets", "https://www.scmp.com/rss/92/feed")]),
    "euronews": ("Euronews", "major", [("Economy", "https://www.euronews.com/rss?level=theme&name=business")]),
    "dw": ("Deutsche Welle", "major", [("Economy", "https://rss.dw.com/rdf/rss-en-bus")]),
    "cbs": ("CBS MoneyWatch", "major", [("Economy", "https://www.cbsnews.com/latest/rss/moneywatch")]),
    "cbc": ("CBC (Canada)", "major", [("Economy", "https://www.cbc.ca/webfeed/rss/rss-business")]),
    "independent": ("The Independent", "major", [("Companies", "https://www.independent.co.uk/news/business/rss")]),
    "boe": ("Bank of England", "official", [("Economy", "https://www.bankofengland.co.uk/rss/news")]),
    "repubblica": ("la Repubblica", "italy", [("Italy", "https://www.repubblica.it/rss/economia/rss2.0.xml")]),
    "wsitalia": ("Wall Street Italia", "italy", [("Italy", "https://www.wallstreetitalia.com/feed/")]),
    "quifinanza": ("QuiFinanza", "italy", [("Italy", "https://quifinanza.it/feed/")]),
    "techcrunch": ("TechCrunch", "other", [("Companies", "https://techcrunch.com/feed/")]),
    "thestreet": ("TheStreet", "other", [("Companies", "https://www.thestreet.com/.rss/full/")]),
    "kiplinger": ("Kiplinger", "other", [("Economy", "https://www.kiplinger.com/feeds/all")]),
    "barchart": ("Barchart", "other", [("Markets", "https://www.barchart.com/news/rss/financials")]),
    "nakedcapitalism": ("Naked Capitalism", "other", [("Economy", "https://www.nakedcapitalism.com/feed")]),
    "abnormal": ("Abnormal Returns", "other", [("Markets", "https://abnormalreturns.com/feed/")]),
    "gcaptain": ("gCaptain (shipping)", "other", [("Commodities", "https://gcaptain.com/feed/")]),
    "theblock": ("The Block", "other", [("Crypto", "https://www.theblock.co/rss.xml")]),
    "bitcoinmag": ("Bitcoin Magazine", "other", [("Crypto", "https://bitcoinmagazine.com/feed")]),
}
ADDED = {"washingtonpost", "sky", "scmp", "euronews", "dw", "cbs", "cbc", "independent", "boe", "repubblica", "wsitalia", "quifinanza", "techcrunch", "thestreet", "kiplinger", "barchart", "nakedcapitalism", "abnormal", "gcaptain", "theblock", "bitcoinmag"}  # sources that came with version 2.1
GROUPS = {"major": "Major newspapers and agencies", "official": "Official", "italy": "Italian", "other": "Other sources, less selective"}
TOPICS = ["Markets", "Companies", "Deals", "Economy", "Commodities", "Crypto", "Italy"]


def read_feed(source, url):
    r = requests.get(url, headers=UA, timeout=12)
    r.raise_for_status()
    out = []
    for e in feedparser.parse(r.content).entries:
        when = e.get("published_parsed") or e.get("updated_parsed")
        title = (e.get("title") or "").strip()
        if not when or not title:
            continue
        name = source
        if "news.google.com" in url:
            publisher = (e.get("source") or {}).get("title") or source
            title = title.removesuffix(f" - {publisher}")
            name = publisher if source.startswith("Google News") else source
        out.append({"title": title, "url": e.get("link", ""), "source": name, "time": timegm(when), "symbols": []})
    return out


def search_news(text, days):
    return read_feed("Google News", GOOGLE.format(quote_plus(f"{text} when:{days}d")))


def search_sec(text, form, days, contact):
    """SEC full-text search: every word of every filing since 2001."""
    params = {"q": text}
    if form:
        params["forms"] = form
    if days:
        params |= {"dateRange": "custom", "startdt": str(date.today() - timedelta(days=days)), "enddt": str(date.today())}
    for attempt in range(5):  # the SEC search often fails once and then works
        r = requests.get("https://efts.sec.gov/LATEST/search-index", params=params, headers={"User-Agent": f"Desk Terminal {contact}"}, timeout=25)
        if r.ok:
            break
        time.sleep(0.8 * (attempt + 1))
    r.raise_for_status()
    hits = r.json()["hits"]
    out = []
    for h in hits["hits"]:
        s, name = h["_source"], h["_id"].split(":")[-1]
        cik, folder = str(int(s["ciks"][0])), s["adsh"].replace("-", "")
        company = re.sub(r"\s*\(CIK \d+\)", "", (s.get("display_names") or ["Unknown"])[0]).strip()
        ticker = re.search(r"\(([A-Z][A-Z.\-]{0,6})[,)]", company)
        out.append({"company": re.sub(r"\s*\([^)]*\)\s*$", "", company), "symbol": ticker.group(1) if ticker else None, "form": s.get("form"),
                    "date": s.get("file_date"), "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{name}"})
    return {"total": hits["total"]["value"], "more": hits["total"]["relation"] == "gte", "rows": out}


REGIONS = {"us": ["NMS", "NYQ", "NGM", "NCM", "ASE"], "it": ["MIL"], "de": ["GER"], "fr": ["PAR"], "gb": ["LSE"], "nl": ["AMS"], "es": ["MCE"], "hk": ["HKG"], "jp": ["JPX"]}
SECTORS = ["Technology", "Financial Services", "Communication Services", "Consumer Cyclical", "Healthcare", "Industrials",
           "Consumer Defensive", "Energy", "Basic Materials", "Utilities", "Real Estate"]


def with_retry(fn, tries=3):
    for i in range(tries):
        try:
            return fn()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def pick(q):
    drop = q.get("fiftyTwoWeekHighChangePercent")
    return {"symbol": q["symbol"], "name": q.get("shortName") or q.get("longName") or "", "price": q.get("regularMarketPrice"), "currency": q.get("currency"),
            "pct": q.get("regularMarketChangePercent"), "cap": q.get("marketCap"), "pe": q.get("trailingPE"),
            "from_high": drop * 100 if drop is not None else None, "volume": q.get("regularMarketVolume")}


def screener(f):
    parts = [Q("eq", ["region", f["region"]]), Q("is-in", ["exchange", *REGIONS[f["region"]]])]
    if f["sector"]:
        parts.append(Q("eq", ["sector", f["sector"]]))
    for key, field, op, scale in (("cap_min", "intradaymarketcap", "gte", 1e6), ("cap_max", "intradaymarketcap", "lte", 1e6),
                                  ("price_max", "intradayprice", "lte", 1), ("pe_max", "peratio.lasttwelvemonths", "lte", 1),
                                  ("growth_min", "totalrevenues1yrgrowth.lasttwelvemonths", "gte", 1), ("short_min", "short_percentage_of_float.value", "gte", 1)):
        if f.get(key) is not None:
            parts.append(Q(op, [field, f[key] * scale]))
    if f.get("pe_max") is not None:
        parts.append(Q("gt", ["peratio.lasttwelvemonths", 0]))
    drop, rows, total = f.get("drop_min"), [], 0
    for offset in range(0, 1000 if drop else 250, 250):
        page = with_retry(lambda: yf.screen(Q("and", parts), size=250, offset=offset, sortField="intradaymarketcap", sortAsc=False))
        rows += [pick(q) for q in page["quotes"]]
        total = page.get("total", len(rows))
        if offset + 250 >= total:
            break
    checked = len(rows)
    if drop:
        rows = [r for r in rows if r["from_high"] is not None and r["from_high"] <= -drop]
    return {"total": total, "checked": checked, "found": len(rows) if drop else total, "rows": rows[:200]}


def heat_sector(name):
    q = Q("and", [Q("is-in", ["exchange", "NMS", "NYQ"]), Q("eq", ["region", "us"]), Q("eq", ["sector", name])])
    rows = [pick(x) for x in with_retry(lambda: yf.screen(q, size=22, sortField="intradaymarketcap", sortAsc=False))["quotes"]]
    return {"sector": name, "rows": [r for r in rows if r["cap"] and r["pct"] is not None]}


HOLDERS = [
    ("Conglomerates", [("Berkshire Hathaway", "1067983"), ("Alphabet", "1652044"), ("NVIDIA", "1045810"), ("Amazon", "1018724"),
                       ("SoftBank", "1065521"), ("Loews", "60086"), ("Icahn", "921669"), ("Markel", "1096343")]),
    ("Funds", [("Bridgewater", "1350694"), ("ARK Invest", "1697748"), ("Pershing Square", "1336528"), ("Duquesne", "1536411")]),
]


def holdings(cik):
    import edgar
    filings = edgar.Company(cik).get_filings(form="13F-HR", amendments=False)

    def table(f):
        d = f.obj().infotable
        d = d[d["Type"].astype(str).str.startswith("Sh") & (d["PutCall"].fillna("") == "")]
        return d.groupby("Cusip").agg(name=("Issuer", "first"), symbol=("Ticker", "first"), value=("Value", "sum"), shares=("SharesPrnAmount", "sum"))
    now, before = filings[0], filings[1] if len(filings) > 1 else None
    a, b = table(now), table(before) if before is not None else None
    total, rows = float(a["value"].sum()), []
    for cusip, r in a.sort_values("value", ascending=False).iterrows():
        old = float(b["shares"].get(cusip, 0)) if b is not None else None
        rows.append({"name": r["name"].title(), "symbol": r["symbol"] if isinstance(r["symbol"], str) and r["symbol"] else None, "value": float(r["value"]),
                     "weight": float(r["value"]) / total * 100, "shares": float(r["shares"]),
                     "move": None if old is None else "new" if old == 0 else (float(r["shares"]) / old - 1) * 100})
    sold = [] if b is None else [{"name": r["name"].title(), "symbol": r["symbol"] if isinstance(r["symbol"], str) else None} for c, r in b.sort_values("value", ascending=False).iterrows() if c not in a.index]
    return {"date": str(now.period_of_report), "filed": str(now.filing_date), "url": now.homepage_url, "total": total, "count": len(rows), "rows": rows[:60], "sold": sold[:20]}


def economic_calendar():
    today = date.today()
    pages = []
    for offset in range(0, 600, 100):
        page = with_retry(lambda: yf.Calendars(start=str(today), end=str(today + timedelta(days=10))).get_economic_events_calendar(limit=100, offset=offset))
        pages.append(page.reset_index())
        if len(page) < 100:
            break
    d = pd.concat(pages).drop_duplicates(["Event", "Region", "Event Time", "For"])
    num = lambda v: None if pd.isna(v) else float(v)
    keep = {"US", "EU", "EZ", "EMU", "DE", "IT", "FR", "GB", "CN", "JP"}
    return [{"event": r["Event"].strip(" *"), "region": r["Region"], "time": pd.Timestamp(r["Event Time"]).timestamp(), "timed": pd.Timestamp(r["Event Time"]).strftime("%H:%M") != "00:00", "period": None if pd.isna(r["For"]) else str(r["For"]),
             "expected": num(r["Expected"]), "last": num(r["Last"]), "actual": num(r["Actual"])}
            for r in d.sort_values("Event Time").to_dict("records") if r["Region"] in keep]
