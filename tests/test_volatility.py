import math
import unittest

import volatility as v

DAY = 86400


def chain(spot, days, vol, rate=0.04, skew=0.0, broken=()):
    """Invented options that all agree with one volatility."""
    years = days / 365
    forward, calls, puts = spot * math.exp(rate * years), [], []
    for k in range(int(spot * 0.7), int(spot * 1.3), 2):
        own = vol - skew * math.log(k / forward)
        for side, call in ((calls, True), (puts, False)):
            p = v.black(forward, k, years, own, call) * math.exp(-rate * years)
            side.append({"strike": float(k), "bid": 0 if k in broken else p * 0.99, "ask": p * 1.01, "last": p, "traded": 1, "volume": 1})
    return calls, puts


class Volatility(unittest.TestCase):
    def test_the_price_gives_back_the_volatility(self):
        for vol in (0.08, 0.25, 1.4):
            for k, call in ((100, True), (90, False), (120, True)):
                p = v.black(101, k, 0.1, vol, call)
                if p > 0.001:
                    self.assertAlmostEqual(v.implied(p, 101, k, 0.1, call), vol, 4)
        self.assertIsNone(v.implied(0, 100, 100, 0.1, True))
        self.assertIsNone(v.implied(5, 110, 100, 0.1, True))  # less than it is worth today

    def test_one_date(self):
        e = v.expiry(*chain(200, 30, 0.3), 200, 0, 30 * DAY)
        self.assertAlmostEqual(e["vol"], 0.3, 2)
        self.assertAlmostEqual(e["skew"], 0, 2)
        self.assertFalse(e["estimated"])
        self.assertGreater(v.expiry(*chain(200, 30, 0.3, skew=0.4), 200, 0, 30 * DAY)["skew"], 0.03)

    def test_last_trades_only_when_there_are_no_quotes(self):
        shut = chain(200, 30, 0.3, broken=range(0, 400))
        self.assertTrue(v.expiry(*shut, 200, 3600, 30 * DAY)["estimated"])
        self.assertIsNone(v.expiry(*shut, 200, 5 * DAY, 30 * DAY))  # trades of another day say nothing
        self.assertIsNone(v.expiry([], [], 200, 0, 30 * DAY))
        self.assertIsNone(v.expiry(*chain(200, 30, 0.3), 200, 40 * DAY, 30 * DAY))

    def test_thirty_days(self):
        terms = [{"days": 20, "vol": 0.4}, {"days": 40, "vol": 0.3}]
        self.assertAlmostEqual(v.at_days(terms, 30), math.sqrt((0.16 * 20 + 0.09 * 40) / 2 / 30))
        self.assertEqual(v.at_days([{"days": 45, "vol": 0.3}], 30), 0.3)
        self.assertIsNone(v.at_days([{"days": 200, "vol": 0.3}], 30))
        self.assertAlmostEqual(v.move(0.2, 365), 0.2)

    def test_realised(self):
        up = [(i, 100 * 1.01 ** i) for i in range(30)]
        self.assertAlmostEqual(v.realised(up)[-1][1], 0)
        zigzag = [(i, 100 if i % 2 else 101) for i in range(41)]
        self.assertEqual(len(v.realised(zigzag)), 21)
        self.assertAlmostEqual(v.realised(zigzag)[-1][1], math.log(1.01) * math.sqrt(252 * 20 / 19), 4)

    def test_rank_needs_history(self):
        self.assertIsNone(v.standing([0.2] * 10, 0.3)["rank"])
        s = v.standing([i / 100 for i in range(10, 110)], 0.35)
        self.assertAlmostEqual(s["rank"], 25 / 99 * 100)
        self.assertEqual(s["percentile"], 25)
        self.assertEqual(v.standing([0.1, 0.2] * 40, 0.5)["rank"], 100)

    def test_dates(self):
        self.assertEqual(v.around([1, 6, 13, 27, 34, 90]), [27, 34])
        self.assertEqual(v.around([48, 90]), [48])
        self.assertEqual(v.pick_dates([]), [])
        self.assertIn(34, v.pick_dates([6, 13, 27, 34, 90, 400]))

    def test_what_a_fund_follows(self):
        for symbol, name, thing, want in (
                ("CSSPX.MI", "iShares Core S&P 500 UCITS ETF USD (Acc)", None, "^SPX"), ("X", "Amundi Nasdaq-100 II UCITS ETF", None, "^NDX"),
                ("X", "Invesco S&P 500 Equal Weight UCITS ETF", None, None), ("X", "WisdomTree S&P 500 3x Daily Leveraged UCITS ETF", None, None),
                ("X", "iShares S&P 500 Information Technology Sector UCITS ETF", None, None), ("X", "iShares Core DAX UCITS ETF", None, "^GDAXI"),
                ("X", "iShares Core MSCI World UCITS ETF", None, None), ("XGDU.DE", "Xtrackers Gold", "Gold", "GLD"), ("BTC-EUR", "Bitcoin", None, "IBIT"),
                ("SPGI", "S&P Global", None, None)):
            self.assertEqual(v.follows(symbol, name, thing), want, name)


if __name__ == "__main__":
    unittest.main()
