"""Which followed tickers a headline is about: by symbol, company name, brand or person."""
import re

from desk import xray

# Words that are also company names: alone they prove nothing.
AMBIGUOUS = {"target", "block", "gap", "unity", "snap", "match", "visa", "shell", "ball", "best", "key", "next", "progressive",
             "global", "energy", "gold", "silver", "copper", "general", "american", "united", "first", "national", "x",
             "advanced", "applied", "international", "bank", "air", "new", "digital", "standard", "royal", "western", "southern", "taiwan", "micro"}
# Capital words common in headlines, never read as a symbol unless written $SYM or (SYM).
ACRONYMS = set("""ADD ALL AND ARE BIG BUY CAN CEO CFO COO CTO CPI PPI PCE GDP PMI ETF ETFS IPO SPAC SEC FED ECB BOE BOJ IMF NATO OPEC USA USD EUR GBP JPY CHF
FOR HAS NEW NOW OUT TOP THE WHY HOW ITS YOU CAR EV EVS AI IT ON ARM AIR FUN LOW KEY MAN ONE TWO SEE BUT NOT WAR TAX OIL GAS EPS FDA FTC DOJ NYSE NASDAQ
FTSE DAX CAC ATH YTD USB PC TV UK EU UN API APP LLC PLC ETN ETC NEXT BEST REAL WELL OPEN CASH FAST LIFE LOVE PLAY SAFE TRUE MOVE HOPE GOOD""".split())
# Words dropped from the end of a name: 'Palantir Technologies' is called 'Palantir'.
GENERIC = set("""technologies technology platforms motors motor systems software therapeutics pharmaceuticals pharma biosciences semiconductor
semiconductors laboratories labs communications entertainment networks industries enterprises international energy resources solutions usa com""".split())
# Brands and people that stand for a company. The key is how the company is called in its own name, so it works on every exchange.
ALSO = {
    "nvidia": "Jensen Huang, GeForce", "tesla": "Elon Musk, Musk, Cybertruck", "apple": "Tim Cook, iPhone, iPad, MacBook",
    "microsoft": "Satya Nadella, Azure, Xbox", "amazon": "Andy Jassy, Jeff Bezos, Bezos, AWS", "alphabet": "Google, YouTube, Waymo, DeepMind, Sundar Pichai",
    "meta": "Meta, Facebook, Instagram, WhatsApp, Zuckerberg", "netflix": "Ted Sarandos, Reed Hastings", "amd": "Lisa Su", "intel": "Lip-Bu Tan",
    "broadcom": "Hock Tan", "palantir": "Alex Karp", "oracle": "Larry Ellison", "salesforce": "Marc Benioff", "adobe": "Photoshop",
    "micron": "Sanjay Mehrotra", "qualcomm": "Snapdragon, Cristiano Amon", "taiwan semiconductor manufacturing": "TSMC",
    "asml": "Christophe Fouquet", "openai": "Sam Altman, ChatGPT", "berkshire hathaway": "Berkshire, Warren Buffett, Buffett",
    "jpmorgan chase": "JPMorgan, JP Morgan, Jamie Dimon", "goldman sachs": "Goldman, David Solomon", "coinbase": "Brian Armstrong",
    "strategy": "MicroStrategy, Michael Saylor", "microstrategy": "Michael Saylor", "walt disney": "Disney", "boeing": "Kelly Ortberg",
    "ford": "Jim Farley", "general motors": "GM, Mary Barra", "uber": "Dara Khosrowshahi", "airbnb": "Brian Chesky", "shopify": "Tobi Lutke",
    "spotify": "Daniel Ek", "super micro computer": "Supermicro", "arm": "Arm Holdings, Rene Haas", "eli lilly": "Lilly, Mounjaro, Zepbound",
    "novo nordisk": "Ozempic, Wegovy", "pfizer": "Albert Bourla", "starbucks": "Brian Niccol", "nike": "Elliott Hill", "exxon mobil": "Exxon, ExxonMobil",
    "coca-cola": "Coke", "ferrari": "Benedetto Vigna", "stellantis": "Fiat, Jeep, Peugeot, Maserati", "eni": "Claudio Descalzi",
    "enel": "Flavio Cattaneo", "intesa sanpaolo": "Intesa, Carlo Messina", "unicredit": "Andrea Orcel", "leonardo": "Roberto Cingolani",
    "rheinmetall": "Armin Papperger", "sap": "SAP", "lvmh moet hennessy louis vuitton": "LVMH, Bernard Arnault", "rocket lab": "Peter Beck",
}
COIN_ALSO = {"bitcoin": "Bitcoin, BTC", "ethereum": "Ethereum", "solana": "Solana", "xrp": "XRP, Ripple", "cardano": "Cardano"}
BOSS = re.compile(r"\b(ceo|chief executive|founder|co-founder|chairman|chairwoman|chairperson|chair)\b", re.I)
FUND_WORDS = re.compile(r"\b(ucits|etf|etp|etc|fund|index)\b", re.I)


def nickname(name):
    """The words by which headlines call a company: 'NVIDIA Corporation' is 'NVIDIA'."""
    name = re.sub(r"\.com\b|\bA/S\b", "", name)
    words = re.sub(r"[,.()]", " ", name).split()
    while len(words) > 1 and (words[-1].lower() in xray.TAIL or len(words[-1]) == 1 or words[-1] == "&"):
        words.pop()
    return " ".join(words)


def short_name(nick):
    """'Palantir Technologies' without the generic ending, or nothing when what is left says too little."""
    words = nick.split()
    while len(words) > 1 and words[-1].lower() in GENERIC:
        words.pop()
    short = " ".join(words)
    return short if short != nick and len(short) >= 4 and short.lower() not in AMBIGUOUS else None


def officers(rows):
    """'First Last' of who leads a company, from Yahoo's list of officers."""
    out = []
    for o in rows or []:
        if not BOSS.search(o.get("title") or ""):
            continue
        name = re.sub(r"^(Mr|Ms|Mrs|Dr|Sir|Prof|Ing|Dott|Herr|M)\.?\s+", "", (o.get("name") or "").strip())
        words = [w for w in name.split(",")[0].split() if not re.fullmatch(r"[A-Z]\.?|Jr\.?|Sr\.?|II|III|IV|Ph\.?D\.?|M\.?B\.?A\.?|CPA|CFA|J\.?D\.?|M\.?D\.?|[A-Z]{3,5}", w)]
        if len(words) >= 2:
            out.append(f"{words[0]} {words[-1]}")
    return list(dict.fromkeys(out))[:4]


def split_words(text):
    return [w for w in (x.strip() for x in re.split(r"[,;\n]", str(text or ""))) if 2 <= len(w) <= 60][:20]


def phrase(word):
    """Short words must be written the same way: 'Meta' is not 'meta'. Longer ones may be all capitals."""
    return re.compile(rf"(?<![\w-]){re.escape(word)}(?!\w)", re.I if len(word) > 4 else 0)


def words_for(symbol, name, people=()):
    """The names, brands and people that stand for one followed security (without the person's own words)."""
    base = symbol.split(".")[0]
    coin = bool(re.search(r"-(EUR|USD)$", symbol))
    if re.search(r"[=^]", symbol) or not coin and (xray.asset(symbol, name) or FUND_WORDS.search(name)):
        return []
    nick = nickname(re.sub(r"\s+(EUR|USD)$", "", name))
    if coin:
        return split_words(COIN_ALSO.get(nick.lower(), nick))
    words = [nick, short_name(nick)]
    if nick.lower() in AMBIGUOUS:  # 'Visa' alone says nothing, 'Visa Inc' does
        words += re.findall(rf"^{re.escape(nick)},? (?:Inc|Corporation|Corp|plc|PLC|Group)\b", name)
    if 3 <= len(nick) <= 4 and nick.upper() not in ACRONYMS:
        words.append(nick.upper())  # 'ENI' for 'Eni'
    low = [w.lower() for w in words if w] + ([base.lower()] if "." not in symbol else [])
    words += split_words(next((ALSO[k] for k in low if k in ALSO), ""))
    words = [w for w in words if w and len(w) >= 2 and w.lower() not in AMBIGUOUS and (len(w) >= 3 or w.isupper())]
    return list(dict.fromkeys([*words, *people]))


def rules(followed, people=None, own=None):
    """[(symbol, [patterns])] for {symbol: name}, {symbol: [officers]} and {symbol: 'the person's own words'}."""
    out = []
    for symbol, name in followed.items():
        name = name or symbol
        patterns = [phrase(w) for w in words_for(symbol, name, (people or {}).get(symbol, ()))]
        # The person's own words count however they are written.
        mine = [re.compile(rf"(?<![\w-]){re.escape(w)}(?!\w)", re.I) for w in split_words((own or {}).get(symbol))]
        base = re.sub(r"-(EUR|USD)$", "", symbol.split(".")[0])
        fund = re.search(r"[=^]", symbol) or FUND_WORDS.search(name)
        if re.fullmatch(r"[A-Z]{1,6}", base) and not fund:
            # $NVDA, (NVDA), NASDAQ: NVDA
            patterns.append(re.compile(rf"\${base}(?![\w-])|(?:\(|\b(?:NASDAQ|NYSE):\s?){base}(?=[):\s,.]|$)"))
            # NVDA alone: only US symbols of three letters or more that are not an ordinary word.
            if "." not in symbol and len(base) >= 3 and base not in ACRONYMS:
                patterns.append(re.compile(rf"(?<![\w$-]){base}(?![\w-])"))
        if patterns or mine:
            out.append((symbol, patterns, mine))
    return out


def find(found_rules, title, text=""):
    """The symbols named by a headline or by the first lines of its article."""
    shouting = title.isupper()
    body = f"{title}\n{text or ''}"
    hits = set()
    for symbol, patterns, mine in found_rules:
        if any(rx.search(body) for rx in mine) or any(shouting or m.group()[0] in "$(" or not m.group()[0].islower() for rx in patterns for m in rx.finditer(body)):
            hits.add(symbol)
    return hits
