"""An export file put back through server.import_export_file. Invented data, no network."""
import copy
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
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

    def snapshot(self):
        exported = server.export_portfolio()
        for rows in exported["data"].values():
            for row in rows:
                row.pop("id", None)
        return exported["data"], exported["preferences"]

    def test_restore_keeps_full_safety_copy(self):
        server.import_export_file(FILE)
        server.put_setting("ui", '{"trader":"Test","onlyOld":true}')
        old = self.snapshot()
        changed = copy.deepcopy(FILE)
        changed["data"]["alerts"] = []
        changed["data"]["isins"] = []
        changed["data"]["watchlist"] = []
        changed["preferences"] = {"trader": "Changed", "onlyNew": True}
        server.import_export_file(changed)
        new = self.snapshot()
        self.assertNotEqual(old, new)
        server.restore_portfolio()
        self.assertEqual(self.snapshot(), old)
        server.restore_portfolio()
        self.assertEqual(self.snapshot(), new)

    def test_transaction_rolls_back_after_mutation(self):
        server.import_export_file(FILE)
        before = self.snapshot()
        backups = server.sql("select saved, data from backups order by saved")
        original = server.sql
        def fail(query, *args, **kwargs):
            if query.startswith("insert or replace into isins"):
                raise RuntimeError("simulated write failure")
            return original(query, *args, **kwargs)
        modified = copy.deepcopy(FILE)
        modified["data"]["positions"][0]["quantity"] = 99
        with patch.object(server, "sql", side_effect=fail):
            with self.assertRaises(RuntimeError):
                server.import_export_file(modified)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(server.sql("select saved, data from backups order by saved"), backups)

    def test_undo_failure_keeps_current_data_and_backup(self):
        server.import_export_file(FILE)
        changed = copy.deepcopy(FILE)
        changed["data"]["positions"][0]["quantity"] = 8
        server.import_export_file(changed)
        before = self.snapshot()
        backups = server.sql("select saved, data from backups order by saved")
        original = server.sql

        def fail(query, *args, **kwargs):
            if query == "delete from backups where saved=?":
                raise RuntimeError("simulated undo write failure")
            return original(query, *args, **kwargs)

        with patch.object(server, "sql", side_effect=fail):
            with self.assertRaises(RuntimeError):
                server.restore_portfolio()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(server.sql("select saved, data from backups order by saved"), backups)

    def test_fired_alert_queue_follows_import_and_undo(self):
        ringing = copy.deepcopy(FILE)
        ringing["data"]["alerts"][0].update(fired=1, fired_price=5)
        server.import_export_file(ringing)
        self.assertEqual(len(server.RINGING), 1)
        self.assertEqual(server.RINGING[0]["symbol"], "AAA")
        server.import_export_file(FILE)
        self.assertEqual(server.RINGING, [])
        server.restore_portfolio()
        self.assertEqual(server.RINGING, server.alert_rows("where fired is not null and not seen"))
        self.assertEqual(len(server.RINGING), 1)

    def test_unrestorable_current_copy_refuses_import(self):
        server.import_export_file(FILE)
        old = server.setting("ui")
        try:
            server.put_setting("ui", '{"oversized":"' + 'x' * 31000 + '"}')
            before = self.snapshot()
            backups = server.sql("select saved, data from backups order by saved")
            # This import overrides the oversized setting. It would otherwise replace an
            # existing portfolio with a backup that the stricter reader cannot restore.
            changed = copy.deepcopy(FILE)
            changed["preferences"]["oversized"] = "small"
            with self.assertRaises(server.HTTPException) as raised:
                server.import_export_file(changed)
            self.assertEqual(raised.exception.status_code, 400)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(server.sql("select saved, data from backups order by saved"), backups)
        finally:
            server.put_setting("ui", old)

    def test_drawings_follow_import_and_undo(self):
        line = {"id": "a", "type": "line", "a": [1.0, 2.0], "b": [3.0, 4.0], "color": "#000000", "opacity": 1.0}
        drawn = lambda: server.export_portfolio()["drawings"]
        server.import_export_file({**FILE, "drawings": {"AAA": [line]}})
        self.assertEqual(drawn(), {"AAA": [line]})
        server.import_export_file(FILE)  # a file made before drawings leaves them alone
        self.assertEqual(drawn(), {"AAA": [line]})
        server.import_export_file({**FILE, "drawings": {"BBB": [line]}})
        self.assertEqual(drawn(), {"BBB": [line]})
        server.restore_portfolio()
        self.assertEqual(drawn(), {"AAA": [line]})
        for bad in ([], {"AAA": "x"}, {"AAA": [{"type": "line"}]}, {"A A": [line]}, {"AAA": [{**line, "color": 1}]}):
            with self.assertRaises(server.HTTPException):
                server.import_export_file({**FILE, "drawings": bad})
            self.assertEqual(drawn(), {"AAA": [line]})
        server.import_export_file({**FILE, "drawings": {}})
        self.assertEqual(drawn(), {})

    def test_bad_file_changes_nothing(self):
        server.import_export_file(FILE)
        before = self.snapshot()
        backups = server.sql("select saved, data from backups order by saved")
        broken = {**FILE, "data": {**FILE["data"], "trades": [{"platform": "Bank", "symbol": "AAA", "date": "soon", "side": "buy", "quantity": 1}]}}
        cases = [broken, {}, {**FILE, "version": 2}, {**FILE, "version": 0}, {**FILE, "version": True},
                 {**FILE, "data": {"positions": FILE["data"]["positions"]}},
                 {**FILE, "data": {**FILE["data"], "positions": FILE["data"]["positions"] * 2}},
                 {**FILE, "preferences": {"bad": float("nan")}}]
        for table, field, value in (("positions", "quantity", 0), ("positions", "quantity", 10**40),
                                    ("trades", "side", "unknown"), ("holdings", "kind", "unknown"),
                                    ("holdings", "amount", -1), ("alerts", "level", -1),
                                    ("alerts", "seen", "true")):
            malformed = copy.deepcopy(FILE)
            malformed["data"][table][0][field] = value
            cases.append(malformed)
        for body in cases:
            with self.assertRaises(server.HTTPException) as raised:
                server.import_export_file(body)
            self.assertEqual(raised.exception.status_code, 400)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(server.sql("select saved, data from backups order by saved"), backups)


if __name__ == "__main__":
    unittest.main()
