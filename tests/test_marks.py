import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from desk import marks

NY = ZoneInfo("America/New_York")


class Marks(unittest.TestCase):
    def test_after_the_close_keeps_its_real_time_and_day(self):
        moment = datetime(2026, 10, 29, 16, 30, tzinfo=NY)
        e = marks.timed("filings", moment, NY, "8-K", "SEC EDGAR")
        self.assertEqual((e["at"], e["day"]), (int(moment.timestamp()), "2026-10-29"))

    def test_day_follows_the_exchange_not_utc(self):
        e = marks.timed("news", datetime(2026, 1, 5, 23, 0, tzinfo=NY), NY, "x", "y")
        self.assertEqual(e["day"], "2026-01-05")

    def test_a_date_is_never_given_a_time(self):
        rows = [("2026-03-02", "buy", 2.0, 200.0, "Broker", ""), ("2026-03-03", "sell", 1.0, None, "Broker", "15:42")]
        bought, sold = marks.trades(rows)
        self.assertEqual((bought["at"], bought["title"], sold["at"], sold["title"]), (None, "Bought 2 for €200.00", None, "Sold 1"))
        self.assertIn("15:42", sold["detail"])

    def test_future_results_are_left_out(self):
        table = pd.DataFrame({"EPS Estimate": [2.0, 1.9], "Reported EPS": [float("nan"), 2.1]},
                             index=pd.DatetimeIndex([datetime(2027, 1, 28, 16, tzinfo=NY), datetime(2026, 10, 29, 16, tzinfo=NY)]))
        out = marks.earnings(table, NY, datetime(2026, 12, 1, tzinfo=NY).timestamp())
        self.assertEqual([e["title"] for e in out], ["Earnings results: EPS 2.10, expected 1.90"])
        self.assertEqual(marks.earnings(None, NY, 0), [])

    def test_only_known_kinds(self):
        self.assertEqual(marks.wanted("news,trades,other"), ["trades", "news"])
        self.assertEqual(marks.wanted(""), [])


if __name__ == "__main__":
    unittest.main()
