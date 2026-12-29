"""The part of OpenBB that server.py uses, asking Yahoo through yfinance. OpenBB does not run on Android."""
import re
from types import SimpleNamespace

import pandas as pd
import yfinance as yf

PROFILE = {"long_description": "longBusinessSummary", "sector": "sector", "industry_category": "industry", "hq_country": "country",
           "company_url": "website", "currency": "currency", "employees": "fullTimeEmployees", "name": "longName",
           "beta": "beta", "shares_float": "floatShares", "shares_short": "sharesShort"}
METRICS = {"market_cap": "marketCap", "pe_ratio": "trailingPE", "forward_pe": "forwardPE", "price_to_book": "priceToBook",
           "revenue_growth": "revenueGrowth", "earnings_growth": "earningsGrowth", "gross_margin": "grossMargins",
           "profit_margin": "profitMargins", "return_on_equity": "returnOnEquity", "debt_to_equity": "debtToEquity",
           "current_ratio": "currentRatio", "beta": "beta", "currency": "currency"}


class Result:
    def __init__(self, frame):
        self.frame = frame

    def to_df(self):
        return self.frame


def facts(fields):
    def ask(symbol, provider=None):
        info = yf.Ticker(symbol).info or {}
        return Result(pd.DataFrame([{ours: info.get(theirs) for ours, theirs in fields.items()}]))
    return ask


def statement(attribute):
    def ask(symbol, provider=None, limit=4):
        table = getattr(yf.Ticker(symbol), attribute)
        if table is None or table.empty:
            raise ValueError(f"No statements for {symbol}")
        frame = table.iloc[:, :limit].T
        frame.columns = [re.sub(r"\W+", "_", str(c)).lower() for c in frame.columns]
        frame.insert(0, "period_ending", [str(d)[:10] for d in frame.index])
        return Result(frame.reset_index(drop=True))
    return ask


def historical(symbol, provider=None, start_date=None):
    frame = yf.Ticker(symbol).history(start=start_date, auto_adjust=False)
    frame.columns = [c.lower() for c in frame.columns]
    return Result(frame)


def company_news(symbols, provider=None, limit=10):
    rows = []
    for symbol in symbols.split(","):
        try:
            found = yf.Ticker(symbol).get_news(count=limit)
        except Exception:
            continue
        for item in found:
            story = item.get("content") or {}
            link = (story.get("canonicalUrl") or story.get("clickThroughUrl") or {}).get("url")
            if story.get("title") and link and story.get("pubDate"):
                rows.append({"date": story["pubDate"], "title": story["title"], "url": link,
                             "source": (story.get("provider") or {}).get("displayName"), "symbol": symbol})
    return Result(pd.DataFrame(rows, columns=["date", "title", "url", "source", "symbol"]).set_index("date"))


obb = SimpleNamespace(
    equity=SimpleNamespace(
        price=SimpleNamespace(historical=historical),
        profile=facts(PROFILE),
        fundamental=SimpleNamespace(metrics=facts(METRICS), income=statement("income_stmt"),
                                    balance=statement("balance_sheet"), cash=statement("cashflow"))),
    news=SimpleNamespace(company=company_news))
