import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

os.environ.setdefault("DESK_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import period_base


def series(start, n):
    days = [start + timedelta(days=i) for i in range(n)]
    return pd.Series([float(i + 1) for i in range(n)], index=days)


class PeriodBase(unittest.TestCase):
    closes = series(date(2024, 1, 1), 1000)  # ends on 2026-09-26

    def test_day_ranges_keep_the_daily_change(self):
        for period in ("LIVE", "1D"):
            self.assertEqual(period_base(self.closes, period), {})

    def test_base_is_the_close_before_the_period(self):
        for period, since in (("1M", "2026-08-25"), ("6M", "2026-03-27"), ("YTD", "2025-12-31"), ("1Y", "2025-09-25")):
            got = period_base(self.closes, period)
            self.assertEqual(got["since"], since, period)
            self.assertEqual(got["base"], self.closes[date.fromisoformat(since)], period)

    def test_five_days_start_at_the_first_candle(self):
        got = period_base(self.closes, "5D", date(2026, 9, 22))
        self.assertEqual(got["since"], "2026-09-21")

    def test_max_and_young_listings_start_at_the_first_close(self):
        first = {"base": 1.0, "since": "2024-01-01"}
        self.assertEqual(period_base(self.closes, "MAX"), first)
        self.assertEqual(period_base(self.closes, "5Y"), first)


if __name__ == "__main__":
    unittest.main()
