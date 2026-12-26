"""An export file put back through server.import_export_file. Invented data, no network."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

FOLDER = tempfile.TemporaryDirectory()
os.environ.setdefault("DESK_DATA", FOLDER.name)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

FILE = {"format": "desk-terminal-export", "version": 1, "preferences": {"trader": "Test"}, "data": {
    "positions": [{"platform": "Bank", "symbol": "AAA", "name": "Invented", "quantity": 2, "cost_eur": 10.5, "manual_date": None}],
    "trades": [{"id": n, "platform": "Bank", "symbol": "AAA", "name": "Invented", "date": f"2026-01-0{n}", "side": "buy", "quantity": 1,
                "amount_eur": 5, "cost_eur": 5, "currency": "EUR", "amount": 5} for n in (2, 1)],
    "watchlist": [{"symbol": "BBB", "name": "Watched", "pos": 1}],
    "holding_since": [{"platform": "Bank", "symbol": "AAA", "since": "2026-01-01"}],
    "holdings": [{"id": 1, "platform": "Bank", "name": "Cash", "kind": "cash", "currency": "EUR", "amount": 100, "cost_eur": 100, "updated": "2026-01-02"}],
    "alerts": [{"id": 1, "symbol": "AAA", "name": "Invented", "kind": "above", "level": 3, "seen": False}],
    "isins": [{"isin": "XX0000000000", "symbol": "AAA"}]}}


class Restore(unittest.TestCase):
    def test_round_trip(self):
        for _ in range(2):  # a second import replaces, it does not add
            self.assertEqual(server.import_export_file(FILE), {"positions": 1, "holdings": 1})
        data = server.export_portfolio()["data"]
        for table, rows in FILE["data"].items():
            expected = sorted(rows, key=lambda r: r.get("id", 0))
            self.assertEqual(len(data[table]), len(expected), table)
            for got, row in zip(data[table], expected):
                for key, value in row.items():
                    if key != "id":
                        self.assertEqual(got[key], value, (table, key))
        ids = [r["id"] for r in data["trades"]]
        server.sql("insert into trades(platform, symbol, date, side, quantity) values('Bank','AAA','2026-02-01','buy',1)")
        self.assertNotIn(server.sql("select max(id) from trades")[0][0], ids)

    def test_bad_file_changes_nothing(self):
        server.import_export_file(FILE)
        broken = {**FILE, "data": {**FILE["data"], "trades": [{"platform": "Bank", "symbol": "AAA", "date": "soon", "side": "buy", "quantity": 1}]}}
        for body in (broken, {}, {**FILE, "version": 2}, {**FILE, "data": {"positions": FILE["data"]["positions"] * 2}}):
            with self.assertRaises(server.HTTPException):
                server.import_export_file(body)
        self.assertEqual(len(server.export_portfolio()["data"]["trades"]), 2)


if __name__ == "__main__":
    unittest.main()
