import unittest
from datetime import date

import dividends

TODAY = date(2026, 6, 30)
D = lambda m, d=1, y=2026: date(y, m, d)


def data(pays, splits=(), next_ex=None, pay_date=None):
    return {"pays": pays, "splits": list(splits), "next_ex": next_ex, "pay_date": pay_date}


def amounts(d, quantity, trades=(), since=None):
    return [e["amount"] for e in dividends.events(d, quantity, list(trades), since, TODAY)]


class Dividends(unittest.TestCase):
    def test_each_payment_uses_the_shares_held_before_the_ex_date(self):
        d = data([(D(2), 1.0), (D(3), 1.0), (D(5), 1.0)])
        trades = [(D(1, 15), "buy", 10), (D(3), "buy", 5), (D(4), "sell", 12)]
        # bought on the ex-date of March: those 5 do not receive it
        self.assertEqual(amounts(d, 3, trades), [10, 10, 3])

    def test_shares_without_a_purchase_need_a_date(self):
        d = data([(D(2), 1.0), (D(5), 1.0)])
        self.assertEqual(amounts(d, 10), [])
        self.assertEqual(amounts(d, 10, since=D(3)), [10])
        self.assertEqual(amounts(d, 15, [(D(4), "buy", 5)]), [5])
        self.assertEqual(amounts(d, 15, [(D(4), "buy", 5)], since=D(1)), [10, 15])

    def test_a_position_since_sold_keeps_its_dividends(self):
        d = data([(D(2), 1.0), (D(5), 1.0)])
        self.assertEqual(amounts(d, 0, [(D(1), "buy", 4), (D(3), "sell", 4)]), [4])

    def test_split(self):
        # one share bought, then split in ten: Yahoo shows the old dividend of 1.00 as 0.10
        d = data([(D(2), 0.1), (D(5), 0.1)], splits=[(D(4), 10.0)])
        got = dividends.events(d, 10, [(D(1), "buy", 1)], None, TODAY)
        self.assertEqual([round(e["amount"], 6) for e in got], [1.0, 1.0])
        self.assertEqual([(e["shares"], e["per_share"]) for e in got], [(1.0, 1.0), (10.0, 0.1)])

    def test_due_and_announced(self):
        due = data([(D(6), 2.0)], next_ex=D(6), pay_date=D(7))
        self.assertEqual(dividends.events(due, 3, [], D(1), TODAY)[0]["status"], "due")
        coming = data([(D(3), 2.0)], next_ex=D(9), pay_date=D(10))
        last = dividends.events(coming, 3, [], None, TODAY)[-1]
        self.assertEqual((last["status"], last["amount"], last["estimated"]), ("announced", 6.0, True))

    def test_estimate_follows_the_same_season(self):
        d = data([(D(9, 1, 2025), 1.0), (D(3), 5.0)], next_ex=D(9))
        self.assertEqual(dividends.events(d, 2, [], None, TODAY)[-1]["amount"], 2.0)


if __name__ == "__main__":
    unittest.main()
