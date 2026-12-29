import unittest
from datetime import date, datetime, timedelta, timezone

from desk import insight

TODAY = date(2026, 6, 30)


def closes(*pairs):
    return [(TODAY - timedelta(days=d), c) for d, c in pairs]


def story(title, days=0, source="Reuters"):
    moment = datetime(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=timezone.utc) - timedelta(days=days)
    return {"title": title, "source": source, "time": moment.timestamp(), "url": "", "symbols": []}


class Insight(unittest.TestCase):
    def test_price_line(self):
        line = insight.price_line(closes((400, 50), (40, 100), (0, 110)), TODAY, ("S&P 500", closes((40, 100), (0, 102))))
        self.assertEqual(line, "Up 10.0% in a month (S&P 500 up 2.0%), up 120.0% in a year. At its highest close of the year.")
        self.assertIsNone(insight.price_line(closes((0, 1)), TODAY))

    def test_results_line(self):
        self.assertEqual(insight.results_line((date(2026, 5, 20), 1.1, 1.0), date(2026, 8, 20), True, TODAY),
                         "Latest results (20 May) beat expectations by 10%. Next results around 20 Aug.")
        self.assertEqual(insight.results_line((date(2026, 5, 20), 1.0, 1.0), None, False, TODAY), "Latest results (20 May) matched expectations.")
        self.assertIsNone(insight.results_line(None, date(2026, 1, 1), False, TODAY))

    def test_missing_data_leaves_sentences_out(self):
        self.assertIsNone(insight.analysts_line(None, 10, 3))
        self.assertIsNone(insight.dividend_line(date(2026, 1, 1), TODAY))
        self.assertIsNone(insight.biggest_day(closes((3, 100), (2, 101)), TODAY))

    def test_headlines_name_the_company_without_spam_or_repeats(self):
        items = [story("Acme wins a large defence contract", 2), story("Acme wins large defence contract today", 3),
                 story("Acme shares sold by Some Capital LLC", 1), story("Markets close higher")]
        self.assertEqual([n["title"] for n in insight.relevant(items, "Acme", 5)], ["Acme wins a large defence contract"])

    def test_benchmark(self):
        self.assertEqual(insight.benchmark("ENI.MI")[1], "FTSE MIB")
        self.assertEqual(insight.benchmark("AIR.PA")[1], "Euro Stoxx 50")
        self.assertIsNone(insight.benchmark("BTC-USD"))


if __name__ == "__main__":
    unittest.main()
