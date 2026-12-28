import unittest

from desk import since


def position(symbol="NVDA", quantity=10, price=100.0, rate=1.0, currency="EUR", platform="Broker", note=""):
    return {"platform": platform, "symbol": symbol, "name": symbol, "quantity": quantity, "currency": currency, "price": price, "rate": rate, "note": note}


def trade(side="buy", quantity=5, euro=600.0, date="2026-01-02", symbol="NVDA", platform="Broker"):
    return {"platform": platform, "symbol": symbol, "name": symbol, "date": date, "side": side, "quantity": quantity, "euro": euro}


def compare(before, after, trades_before=(), trades_after=()):
    return since.compare({"positions": before, "trades": list(trades_before)}, {"positions": after, "trades": list(trades_after)}, "2026-01-01")


class Since(unittest.TestCase):
    def test_a_purchase_is_not_a_gain(self):
        d = compare([position()], [position(quantity=15)], trades_after=[trade()])
        self.assertEqual((d["move"], d["flow"]), (0, 500))
        self.assertEqual((d["up"], d["unexplained"], len(d["trades"])), ([], [], 1))

    def test_new_instrument_is_only_activity(self):
        d = compare([], [position()], trades_after=[trade(quantity=10, euro=800)])
        self.assertEqual((d["move"], d["flow"]), (0, 1000))

    def test_price_and_currency_add_up(self):
        d = compare([position(price=100, rate=0.9, currency="USD")], [position(price=110, rate=0.8, currency="USD")])
        self.assertAlmostEqual(d["move"], -20)
        self.assertAlmostEqual(d["fx"], -100)
        self.assertAlmostEqual(d["price"], 80)
        self.assertAlmostEqual(d["flow"], 0)

    def test_only_the_shares_held_all_along_count(self):
        d = compare([position()], [position(price=110)], trades_after=[trade("sell", 4, 440), trade("buy", 4, 430)])
        self.assertAlmostEqual(d["move"], 60)

    def test_an_old_sale_typed_late_does_not_hide_the_move(self):
        d = compare([position()], [position(price=110)], trades_after=[trade("sell", 4, date="2025-05-01"), trade("buy", 4, date="2025-04-01")])
        self.assertAlmostEqual(d["move"], 100)

    def test_importing_again_is_not_activity(self):
        d = compare([position()], [position()], [trade()], [trade()])
        self.assertEqual((d["trades"], d["deleted"], d["unexplained"]), ([], [], []))

    def test_change_without_an_entry(self):
        d = compare([position()], [position(quantity=12)])
        self.assertEqual(d["unexplained"][0]["quantity"], 2)
        self.assertEqual(d["move"], 0)

    def test_missing_quote_is_left_out_and_reported(self):
        d = compare([position(), position("AAPL")], [position(price=None), position("AAPL", price=90)])
        self.assertEqual((d["counted"], d["held"], [m["symbol"] for m in d["missing"]]), (1, 2, ["NVDA"]))
        self.assertAlmostEqual(d["start"], 1000)
        self.assertAlmostEqual(d["move"], -100)

    def test_top_three_each_way_and_platforms_together(self):
        before = [position(s) for s in "ABCDE"] + [position("A", platform="Other")]
        after = [position(s, price=100 + i) for i, s in enumerate("ABCDE", 1)] + [position("A", price=101, platform="Other")]
        d = compare(before, after)
        self.assertEqual([r["symbol"] for r in d["up"]], ["E", "D", "C"])
        self.assertEqual(d["down"], [])
        self.assertAlmostEqual(d["move"], 160)


if __name__ == "__main__":
    unittest.main()
