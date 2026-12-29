"""Research sources: topic news, news search, SEC full text, screener, heat map, big holders."""
import html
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
NEWS_IN = "https://news.google.com/rss/search?q={0}&hl={1}&gl={2}&ceid={2}:{1}"  # one site, in its own language
# id: (name, group, country, language, [(topic, address), ...]). Every one can be switched on or off from the NEWS page.
# Only the group "main" is on at the start. Headlines in other languages are translated into English.
SOURCES = {
    "wsj": ("The Wall Street Journal", "main", "United States", "en", [("Markets", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"), ("Companies", "https://feeds.content.dowjones.io/public/rss/WSJcomUSBusiness")]),
    "bloomberg": ("Bloomberg", "main", "United States", "en", [("Markets", "https://feeds.bloomberg.com/markets/news.rss"), ("Companies", "https://feeds.bloomberg.com/technology/news.rss")]),
    "cnbc": ("CNBC", "main", "United States", "en", [("Markets", "https://news.google.com/rss/search?q=site%3Acnbc.com+%28stocks+OR+markets+OR+economy%29+when%3A1d&hl=en-US&gl=US&ceid=US:en")]),
    "nyt": ("The New York Times", "main", "United States", "en", [("Companies", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"), ("Economy", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml")]),
    "marketwatch": ("MarketWatch", "main", "United States", "en", [("Markets", "https://feeds.content.dowjones.io/public/rss/mw_topstories"), ("Markets", "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines")]),
    "yahoo": ("Yahoo Finance", "main", "United States", "en", []),
    "reuters": ("Reuters", "main", "United Kingdom", "en", [("Markets", "https://news.google.com/rss/search?q=site%3Areuters.com+%28markets+OR+stocks+OR+economy%29+when%3A1d&hl=en-US&gl=US&ceid=US:en")]),
    "ft": ("Financial Times", "main", "United Kingdom", "en", [("Markets", "https://www.ft.com/markets?format=rss"), ("Companies", "https://www.ft.com/companies?format=rss")]),
    "washingtonpost": ("The Washington Post", "us_large", "United States", "en", [("Companies", "https://feeds.washingtonpost.com/rss/business")]),
    "fortune": ("Fortune", "us_large", "United States", "en", [("Companies", "https://fortune.com/feed/")]),
    "forbes": ("Forbes", "us_large", "United States", "en", [("Companies", "https://www.forbes.com/business/feed/")]),
    "ibd": ("Investor's Business Daily", "us_large", "United States", "en", [("Markets", "https://www.investors.com/feed/")]),
    "insider": ("Business Insider", "us_large", "United States", "en", [("Companies", "https://feeds.businessinsider.com/custom/all")]),
    "nbc": ("NBC News", "us_large", "United States", "en", [("Companies", "https://feeds.nbcnews.com/nbcnews/public/business")]),
    "abcnews": ("ABC News", "us_large", "United States", "en", [("Economy", "https://abcnews.go.com/abcnews/moneyheadlines")]),
    "cbs": ("CBS MoneyWatch", "us_large", "United States", "en", [("Economy", "https://www.cbsnews.com/latest/rss/moneywatch")]),
    "foxbusiness": ("Fox Business", "us_large", "United States", "en", [("Markets", "https://moxie.foxbusiness.com/google-publisher/markets.xml")]),
    "latimes": ("Los Angeles Times", "us_large", "United States", "en", [("Companies", "https://www.latimes.com/business/rss2.0.xml")]),
    "fed": ("Federal Reserve", "us_large", "United States", "en", [("Economy", "https://www.federalreserve.gov/feeds/press_all.xml")]),
    "secnews": ("SEC announcements", "us_large", "United States", "en", [("Economy", "https://www.sec.gov/news/pressreleases.rss")]),
    "seekingalpha": ("Seeking Alpha", "us_medium", "United States", "en", [("Companies", "https://seekingalpha.com/market_currents.xml")]),
    "benzinga": ("Benzinga", "us_medium", "United States", "en", [("Companies", "https://www.benzinga.com/feed")]),
    "fool": ("The Motley Fool", "us_medium", "United States", "en", [("Companies", "https://www.fool.com/a/feeds/foolwatch?format=rss2&id=foolwatch&apikey=foolwatch-feed")]),
    "barchart": ("Barchart", "us_medium", "United States", "en", [("Markets", "https://www.barchart.com/news/rss/financials")]),
    "kiplinger": ("Kiplinger", "us_medium", "United States", "en", [("Economy", "https://www.kiplinger.com/feeds/all")]),
    "thestreet": ("TheStreet", "us_medium", "United States", "en", [("Companies", "https://www.thestreet.com/.rss/full/")]),
    "marketbeat": ("MarketBeat", "us_medium", "United States", "en", [("Companies", "https://www.marketbeat.com/feed/")]),
    "techcrunch": ("TechCrunch", "us_medium", "United States", "en", [("Companies", "https://techcrunch.com/feed/")]),
    "quartz": ("Quartz", "us_medium", "United States", "en", [("Economy", "https://qz.com/rss")]),
    "inc": ("Inc.", "us_medium", "United States", "en", [("Companies", "https://www.inc.com/rss/")]),
    "google": ("Google News, mixed publishers", "us_medium", "United States", "en", [("Deals", "https://news.google.com/rss/search?q=%28merger+OR+acquisition+OR+takeover+OR+conglomerate+OR+spin-off%29+stock+when%3A2d&hl=en-US&gl=US&ceid=US:en"), ("Economy", "https://news.google.com/rss/search?q=%28inflation+OR+%22interest+rates%22+OR+%22central+bank%22+OR+tariffs%29+economy+when%3A1d&hl=en-US&gl=US&ceid=US:en")]),
    "prnewswire": ("PR Newswire", "us_medium", "United States", "en", [("Deals", "https://www.prnewswire.com/rss/financial-services-latest-news/acquisitions-mergers-and-takeovers-list.rss")]),
    "investorplace": ("InvestorPlace", "us_small", "United States", "en", [("Companies", "https://investorplace.com/feed/")]),
    "wall247": ("24/7 Wall St.", "us_small", "United States", "en", [("Companies", "https://247wallst.com/feed/")]),
    "zerohedge": ("ZeroHedge", "us_small", "United States", "en", [("Markets", "https://cms.zerohedge.com/fullrss2.xml")]),
    "wolfstreet": ("Wolf Street", "us_small", "United States", "en", [("Economy", "https://wolfstreet.com/feed/")]),
    "nakedcapitalism": ("Naked Capitalism", "us_small", "United States", "en", [("Economy", "https://www.nakedcapitalism.com/feed")]),
    "abnormal": ("Abnormal Returns", "us_small", "United States", "en", [("Markets", "https://abnormalreturns.com/feed/")]),
    "gcaptain": ("gCaptain (shipping)", "us_small", "United States", "en", [("Commodities", "https://gcaptain.com/feed/")]),
    "oilprice": ("OilPrice.com", "us_small", "United States", "en", [("Commodities", "https://oilprice.com/rss/main")]),
    "cointelegraph": ("Cointelegraph", "us_small", "United States", "en", [("Crypto", "https://cointelegraph.com/rss")]),
    "theblock": ("The Block", "us_small", "United States", "en", [("Crypto", "https://www.theblock.co/rss.xml")]),
    "decrypt": ("Decrypt", "us_small", "United States", "en", [("Crypto", "https://decrypt.co/feed")]),
    "bitcoinmag": ("Bitcoin Magazine", "us_small", "United States", "en", [("Crypto", "https://bitcoinmagazine.com/feed")]),
    "economist": ("The Economist", "world_large", "United Kingdom", "en", [("Economy", "https://www.economist.com/finance-and-economics/rss.xml")]),
    "guardian": ("The Guardian", "world_large", "United Kingdom", "en", [("Companies", "https://www.theguardian.com/uk/business/rss")]),
    "bbc": ("BBC Business", "world_large", "United Kingdom", "en", [("Companies", "https://feeds.bbci.co.uk/news/business/rss.xml")]),
    "sky": ("Sky News", "world_large", "United Kingdom", "en", [("Companies", "https://feeds.skynews.com/feeds/rss/business.xml")]),
    "independent": ("The Independent", "world_large", "United Kingdom", "en", [("Companies", "https://www.independent.co.uk/news/business/rss")]),
    "lesechos": ("Les Echos", "world_large", "France", "fr", [("Markets", NEWS_IN.format(quote_plus("site:www.lesechos.fr (bourse OR marchés OR économie OR entreprises) when:2d"), "fr", "FR"))]),
    "lemonde": ("Le Monde", "world_large", "France", "fr", [("Economy", "https://www.lemonde.fr/economie/rss_full.xml")]),
    "figaro": ("Le Figaro", "world_large", "France", "fr", [("Economy", "https://www.lefigaro.fr/rss/figaro_economie.xml"), ("Markets", "https://www.lefigaro.fr/rss/figaro_bourse.xml")]),
    "handelsblatt": ("Handelsblatt", "world_large", "Germany", "de", [("Markets", "https://www.handelsblatt.com/contentexport/feed/finanzen")]),
    "faz": ("Frankfurter Allgemeine", "world_large", "Germany", "de", [("Markets", "https://www.faz.net/rss/aktuell/finanzen/")]),
    "spiegel": ("Der Spiegel", "world_large", "Germany", "de", [("Economy", "https://www.spiegel.de/wirtschaft/index.rss")]),
    "sole": ("Il Sole 24 Ore", "world_large", "Italy", "it", [("Markets", "https://www.ilsole24ore.com/rss/finanza.xml"), ("Markets", "https://www.ilsole24ore.com/rss/economia.xml")]),
    "repubblica": ("la Repubblica", "world_large", "Italy", "it", [("Economy", "https://www.repubblica.it/rss/economia/rss2.0.xml")]),
    "elpais": ("El País", "world_large", "Spain", "es", [("Economy", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/economia/portada")]),
    "scmp": ("South China Morning Post", "world_large", "Hong Kong", "en", [("Markets", "https://www.scmp.com/rss/92/feed")]),
    "japantimes": ("The Japan Times", "world_large", "Japan", "en", [("Companies", "https://www.japantimes.co.jp/feed/")]),
    "economictimes": ("The Economic Times", "world_large", "India", "en", [("Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms")]),
    "globemail": ("The Globe and Mail", "world_large", "Canada", "en", [("Companies", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/")]),
    "ecb": ("European Central Bank", "world_large", "Euro area", "en", [("Economy", "https://www.ecb.europa.eu/rss/press.html")]),
    "boe": ("Bank of England", "world_large", "United Kingdom", "en", [("Economy", "https://www.bankofengland.co.uk/rss/news")]),
    "latribune": ("La Tribune", "world_medium", "France", "fr", [("Economy", "https://www.latribune.fr/feed.xml")]),
    "bfm": ("BFM Business", "world_medium", "France", "fr", [("Economy", "https://www.bfmtv.com/rss/economie/")]),
    "challenges": ("Challenges", "world_medium", "France", "fr", [("Companies", "https://www.challenges.fr/rss.xml")]),
    "capital": ("Capital", "world_medium", "France", "fr", [("Economy", "https://feed.prismamediadigital.com/v1/cap/rss")]),
    "lexpress": ("L'Express", "world_medium", "France", "fr", [("Economy", "https://www.lexpress.fr/arc/outboundfeeds/rss/economie.xml")]),
    "liberation": ("Libération", "world_medium", "France", "fr", [("Economy", "https://www.liberation.fr/arc/outboundfeeds/rss/category/economie/?outputType=xml")]),
    "franceinfo": ("Franceinfo", "world_medium", "France", "fr", [("Economy", "https://www.francetvinfo.fr/economie.rss")]),
    "france24": ("France 24", "world_medium", "France", "en", [("Economy", "https://www.france24.com/en/business-tech/rss")]),
    "usinenouvelle": ("L'Usine Nouvelle", "world_medium", "France", "fr", [("Companies", NEWS_IN.format(quote_plus("site:usinenouvelle.com (industrie OR usine OR entreprise) when:2d"), "fr", "FR"))]),
    "euronews": ("Euronews", "world_medium", "France", "en", [("Economy", "https://www.euronews.com/rss?level=theme&name=business")]),
    "tagesschau": ("Tagesschau", "world_medium", "Germany", "de", [("Economy", "https://www.tagesschau.de/wirtschaft/index~rss2.xml")]),
    "ntv": ("n-tv", "world_medium", "Germany", "de", [("Economy", "https://www.n-tv.de/wirtschaft/rss")]),
    "dw": ("Deutsche Welle", "world_medium", "Germany", "en", [("Economy", "https://rss.dw.com/rdf/rss-en-bus")]),
    "ansa": ("ANSA", "world_medium", "Italy", "it", [("Economy", "https://www.ansa.it/sito/notizie/economia/economia_rss.xml")]),
    "expansion": ("Expansión", "world_medium", "Spain", "es", [("Markets", "https://e00-expansion.uecdn.es/rss/mercados.xml")]),
    "nzz": ("Neue Zürcher Zeitung", "world_medium", "Switzerland", "de", [("Markets", "https://www.nzz.ch/finanzen.rss")]),
    "nos": ("NOS", "world_medium", "Netherlands", "nl", [("Economy", "https://feeds.nos.nl/nosnieuwseconomie")]),
    "rte": ("RTÉ", "world_medium", "Ireland", "en", [("Economy", "https://www.rte.ie/feeds/rss/?index=/news/business/")]),
    "cbc": ("CBC", "world_medium", "Canada", "en", [("Economy", "https://www.cbc.ca/webfeed/rss/rss-business")]),
    "financialpost": ("Financial Post", "world_medium", "Canada", "en", [("Markets", "https://financialpost.com/feed/")]),
    "infomoney": ("InfoMoney", "world_medium", "Brazil", "pt", [("Markets", "https://www.infomoney.com.br/feed/")]),
    "mint": ("Mint", "world_medium", "India", "en", [("Markets", "https://www.livemint.com/rss/markets")]),
    "koreaherald": ("The Korea Herald", "world_medium", "South Korea", "en", [("Companies", "https://www.koreaherald.com/rss/kh_Business")]),
    "cna": ("CNA", "world_medium", "Singapore", "en", [("Companies", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936")]),
    "straitstimes": ("The Straits Times", "world_medium", "Singapore", "en", [("Economy", "https://www.straitstimes.com/news/business/rss.xml")]),
    "smh": ("The Sydney Morning Herald", "world_medium", "Australia", "en", [("Companies", "https://www.smh.com.au/rss/business.xml")]),
    "abcau": ("ABC Australia", "world_medium", "Australia", "en", [("Economy", "https://www.abc.net.au/news/feed/51892/rss.xml")]),
    "zonebourse": ("Zonebourse", "world_small", "France", "fr", [("Markets", NEWS_IN.format(quote_plus("site:zonebourse.com (action OR bourse OR résultats) when:2d"), "fr", "FR"))]),
    "boursorama": ("Boursorama", "world_small", "France", "fr", [("Markets", NEWS_IN.format(quote_plus("site:boursorama.com (bourse OR action OR marchés) when:2d"), "fr", "FR"))]),
    "vingtminutes": ("20 Minutes", "world_small", "France", "fr", [("Economy", "https://www.20minutes.fr/feeds/rss-economie.xml")]),
    "finanzennet": ("finanzen.net", "world_small", "Germany", "de", [("Markets", "https://www.finanzen.net/rss/news")]),
    "finanzaonline": ("FinanzaOnline", "world_small", "Italy", "it", [("Markets", "https://www.finanzaonline.com/feed")]),
    "money": ("Money.it", "world_small", "Italy", "it", [("Economy", "https://www.money.it/spip.php?page=backend")]),
    "quifinanza": ("QuiFinanza", "world_small", "Italy", "it", [("Economy", "https://quifinanza.it/feed/")]),
    "wsitalia": ("Wall Street Italia", "world_small", "Italy", "it", [("Markets", "https://www.wallstreetitalia.com/feed/")]),
    "googleit": ("Google News, Italian edition", "world_small", "Italy", "it", [("Economy", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=it&gl=IT&ceid=IT:it")]),
    "investing": ("Investing.com", "world_small", "Cyprus", "en", [("Markets", "https://www.investing.com/rss/news_25.rss")]),
    "investinglive": ("investingLive", "world_small", "Australia", "en", [("Markets", "https://investinglive.com/feed/")]),
    "stockhead": ("Stockhead", "world_small", "Australia", "en", [("Markets", "https://stockhead.com.au/feed/")]),
    "mining": ("Mining.com", "world_small", "Canada", "en", [("Commodities", "https://www.mining.com/feed/")]),
    "finbold": ("Finbold", "world_small", "Lithuania", "en", [("Crypto", "https://finbold.com/feed/")]),
}
GROUPS = {"main": "Main news", "us_large": "United States, large", "us_medium": "United States, medium", "us_small": "United States, small",
          "world_large": "Other countries, large", "world_medium": "Other countries, medium", "world_small": "Other countries, small"}
TOPICS = ["Markets", "Companies", "Deals", "Economy", "Commodities", "Crypto", "World"]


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
        # Google News puts other headlines in its summary, so only the title counts there.
        text = "" if "news.google.com" in url else html.unescape(re.sub(r"<[^>]*>", " ", e.get("summary") or ""))[:400]
        out.append({"title": title, "url": e.get("link", ""), "source": name, "time": timegm(when), "symbols": [], "text": text})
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
    return {"symbol": q["symbol"], "name": q.get("shortName") or q.get("longName") or "", "price": q.get("regularMarketPrice"), "time": q.get("regularMarketTime"), "currency": q.get("currency"),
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
