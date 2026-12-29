import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("DESK_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class BreakEven(unittest.TestCase):
    def setUp(self):
        for platform, symbol, qty, cost, manual in (("A", "TEST", 3, 300, None), ("B", "TEST", 1, 140, None), ("A", "TYPED", 1, 50, 60.0)):
            server.sql("insert or replace into positions(platform, symbol, name, quantity, cost_eur, manual_price_eur) values(?,?,?,?,?,?)",
                       [platform, symbol, symbol, qty, cost, manual])

    def tearDown(self):
        server.sql("delete from positions where symbol in ('TEST', 'TYPED')")

    def test_average_of_all_platforms_in_the_listing_currency(self):
        with mock.patch.object(server, "quote", return_value={"currency": "USD"}), mock.patch.object(server, "eur_rate", return_value=0.8):
            out = server.breakeven("test,TYPED,NONE")
        self.assertEqual(list(out), ["TEST"])
        self.assertAlmostEqual(out["TEST"]["price"], 440 / 4 / 0.8)
        self.assertEqual(out["TEST"]["currency"], "USD")


if __name__ == "__main__":
    unittest.main()
