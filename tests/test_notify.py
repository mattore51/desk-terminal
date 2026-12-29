import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desk import notify

NOW = 1_800_000_000


def headline(title, symbols, age=60, source="Reuters"):
    return {"title": title, "symbols": symbols, "time": NOW - age, "source": source, "url": "https://example.com/" + title.replace(" ", "-")}


class Terminal:
    """Just what notify.check asks of server.py."""

    def __init__(self, prefs=None, waiting=(), news=()):
        self.DATA = Path(tempfile.mkdtemp())
        self.prefs, self.rows, self.items = prefs or {}, [dict(a) for a in waiting], list(news)

    def ui_settings(self):
        return self.prefs

    def alert_rows(self, where=""):
        if "seen" in where:
            return [a for a in self.rows if a["fired"] and not a["seen"]]
        return [a for a in self.rows if not a["fired"]]

    def quotes(self, symbols):
        return {s: {"price": 90.0, "pct": -2.0, "currency": "USD"} for s in symbols}

    def is_hit(self, a, price, pct):
        return price <= a["level"] if a["kind"] == "below" else price >= a["level"]

    def fire(self, a, price):
        a.update(fired=NOW, fired_price=price)

    def followed(self):
        return {"AAPL": "Apple", "NVDA": "NVIDIA"}

    def news_mine(self):
        return {"items": self.items}


def waiting(level):
    return {"symbol": "AAPL", "name": "Apple", "kind": "below", "level": level, "note": "", "fired": None, "fired_price": None, "seen": False}


class Alerts(unittest.TestCase):
    def test_a_reached_alert_is_shown_once(self):
        terminal = Terminal(waiting=[waiting(100)])
        first = notify.check(terminal, True, NOW)
        self.assertEqual([n["title"] for n in first["notes"]], ["Price alert: AAPL"])
        self.assertEqual(first["notes"][0]["text"], "Apple fell to 90.00 USD")
        self.assertEqual(first["notes"][0]["open"], "GP AAPL")
        self.assertEqual(notify.check(terminal, True, NOW + 900)["notes"], [])
        self.assertFalse(first["watching"])

    def test_nothing_is_counted_as_shown_while_notifications_are_blocked(self):
        terminal = Terminal(waiting=[waiting(100)])
        self.assertEqual(notify.check(terminal, False, NOW)["notes"], [])
        self.assertEqual(len(notify.check(terminal, True, NOW)["notes"]), 1)

    def test_keeps_looking_while_an_alert_waits(self):
        result = notify.check(Terminal(waiting=[waiting(50)]), True, NOW)
        self.assertEqual(result, {"notes": [], "watching": True})


class News(unittest.TestCase):
    ON = {"newsAlerts": True, "newsAlertSince": NOW - 3600}

    def test_off_until_the_user_asks(self):
        result = notify.check(Terminal(news=[headline("Apple rises", ["AAPL"])]), True, NOW)
        self.assertEqual(result, {"notes": [], "watching": False})

    def test_only_new_headlines_once(self):
        terminal = Terminal(self.ON, news=[headline("Apple rises", ["AAPL"]), headline("Old story", ["AAPL"], age=7200)])
        self.assertEqual([n["text"] for n in notify.check(terminal, True, NOW)["notes"]], ["Apple rises"])
        self.assertEqual(notify.check(terminal, True, NOW + 900)["notes"], [])

    def test_only_the_chosen_shares(self):
        prefs = {**self.ON, "newsAlertOff": ["AAPL"], "names": {"NVDA": {"code": "NVD"}}}
        terminal = Terminal(prefs, news=[headline("Apple rises", ["AAPL"]), headline("Chips and phones", ["AAPL", "NVDA"])])
        notes = notify.check(terminal, True, NOW)["notes"]
        self.assertEqual([(n["title"], n["text"]) for n in notes], [("NVD · Reuters", "Chips and phones")])

    def test_many_headlines_become_a_few_and_a_count(self):
        terminal = Terminal(self.ON, news=[headline(f"Story {i}", ["NVDA"], age=60 + i) for i in range(7)])
        notes = notify.check(terminal, True, NOW)["notes"]
        self.assertEqual(len(notes), notify.MOST_NEWS + 1)
        self.assertEqual(notes[-1]["text"], "3 more new headlines about your shares")


if __name__ == "__main__":
    unittest.main()
