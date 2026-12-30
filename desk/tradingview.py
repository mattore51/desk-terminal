"""Which symbol of TradingView's free chart widget stands for one of ours, and what to say about its prices.

The free widget does not carry every market, and there is no way for the page to tell from outside the
frame whether a symbol loaded. So only markets that were seen to work are mapped; for the rest the app
keeps showing its own chart. Checked against the widget on 2026-12-30.
"""

DELAYED = "TradingView prices are delayed 15 minutes or more."
END_OF_DAY = "For this market TradingView's free chart has end-of-day prices only: no minute or hour candles."
INDICATIVE = "TradingView shows indicative prices here, which may differ a little from the ones above."
SIMILAR = "TradingView's free chart does not carry this exact one. It shows {}, so prices differ from the ones above."

# Yahoo suffix: TradingView exchange and what its free prices are
SUFFIXES = {
    "PA": ("EURONEXT", DELAYED), "AS": ("EURONEXT", DELAYED), "BR": ("EURONEXT", DELAYED), "LS": ("EURONEXT", DELAYED),
    "MC": ("BME", DELAYED), "CO": ("OMXCOP", DELAYED), "ST": ("OMXSTO", DELAYED), "HE": ("OMXHEX", DELAYED),
    "OL": ("OSL", DELAYED), "TO": ("TSX", DELAYED), "AX": ("ASX", DELAYED),
    "MI": ("MIL", END_OF_DAY), "DE": ("XETR", END_OF_DAY), "SW": ("SIX", END_OF_DAY), "VI": ("VIE", END_OF_DAY),
    "WA": ("GPW", END_OF_DAY),
}
# Yahoo's exchange code for the symbols that have no suffix (the US ones)
US = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NYQ": "NYSE", "PCX": "AMEX", "ASE": "AMEX",
      "BTS": "CBOE", "PNK": "OTC", "OQB": "OTC", "OQX": "OTC"}
SPECIAL = {
    "FTSEMIB.MI": ("INDEX:FTSEMIB", END_OF_DAY), "^GDAXI": ("XETR:DAX", END_OF_DAY),
    "^STOXX50E": ("INDEX:SX5E", END_OF_DAY), "^N225": ("INDEX:NKY", END_OF_DAY), "^HSI": ("INDEX:HSI", END_OF_DAY),
    "^GSPC": ("FOREXCOM:SPXUSD", SIMILAR.format("an S&P 500 contract")),
    "^NDX": ("FOREXCOM:NSXUSD", SIMILAR.format("a Nasdaq 100 contract")),
    "^DJI": ("FOREXCOM:DJI", INDICATIVE),
    "GC=F": ("TVC:GOLD", SIMILAR.format("the spot price of gold")),
    "SI=F": ("TVC:SILVER", SIMILAR.format("the spot price of silver")),
    "PL=F": ("TVC:PLATINUM", SIMILAR.format("the spot price of platinum")),
    "PA=F": ("TVC:PALLADIUM", SIMILAR.format("the spot price of palladium")),
    "CL=F": ("TVC:USOIL", SIMILAR.format("a WTI crude oil contract")),
    "BZ=F": ("TVC:UKOIL", SIMILAR.format("a Brent crude oil contract")),
}


def needs_exchange(s):
    """Only a plain US symbol needs to be told which exchange lists it."""
    return s not in SPECIAL and not any(c in s for c in ".=^") and not _crypto(s)


def _crypto(s):
    base, _, money = s.partition("-")
    return money in ("USD", "EUR") and base.isalnum()


def chart(s, exchange=None):
    """{"symbol": TradingView's, "note": about its prices}; symbol is None when the widget cannot show it."""
    if s in SPECIAL:
        symbol, note = SPECIAL[s]
    elif _crypto(s):
        symbol, note = "CRYPTO:" + s.replace("-", ""), INDICATIVE
        if s.endswith("-EUR"):  # the pooled feed has no euro pairs
            symbol = "COINBASE:" + s.replace("-", "")
    elif s.endswith("=X") and len(s) in (5, 8):
        pair = s[:-2]
        symbol, note = "FX_IDC:" + (pair if len(pair) == 6 else "USD" + pair), INDICATIVE
    elif "." in s and s.rsplit(".", 1)[1] in SUFFIXES:
        code, market = s.rsplit(".", 1)
        exchange, note = SUFFIXES[market]
        symbol = f"{exchange}:{code.replace('-', '_')}"
    elif needs_exchange(s) and exchange in US:
        symbol, note = f"{US[exchange]}:{s.replace('-', '.')}", DELAYED
    else:
        return {"symbol": None, "note": "TradingView's free chart does not carry this one, so this is the Desk Terminal chart."}
    return {"symbol": symbol, "note": note}
