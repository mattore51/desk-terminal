"""Overlapping broker exports: importer.parse and server.apply_import on a disposable database.
Invented data, no network. Run with the app's libraries installed: python -m unittest discover tests
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FOLDER = tempfile.TemporaryDirectory()
os.environ["DESK_DATA"] = os.environ.get("DESK_TEST_DATA") or FOLDER.name
from desk import importer  # noqa: E402
import server  # noqa: E402

ISIN = "US67066G1040"
HEAD = "date;time;account;reference;type;isin;description;shares;price;amount;fee;currency\n"


def line(ref="", price=100, qty=2, time="", account="", amount=None, fee=""):
    return f"2026-10-05;{time};{account};{ref};Buy;{ISIN};NVIDIA;{qty};{price};{amount or price * qty};{fee};EUR\n"


class Reconcile(unittest.TestCase):
    def setUp(self):
        for table in ("positions", "trades", "backups", "isins"):
            server.sql(f"delete from {table}")

    def send(self, *lines, mode="add", **extra):
        d = importer.parse((HEAD + "".join(lines)).encode())
        server.IMPORTS["test"] = {"data": b"", **d}
        return {"id": "test", "platform": "Broker", "mode": mode, "symbols": {ISIN: "NVDA"}, **extra}

    def add(self, *lines, **extra):
        return server.apply_import(self.send(*lines, **extra))["notes"]

    def preview(self, *lines, **extra):
        return server.preview_import(self.send(*lines, **extra))

    def held(self):
        rows = server.sql("select quantity, cost_eur from positions where platform='Broker' and symbol='NVDA'")
        return tuple(round(x, 6) for x in rows[0]) if rows else (0, 0)

    def test_two_purchases_in_separate_files(self):
        self.add(line("A1"))
        self.add(line("A2", 110))
        self.assertEqual(self.held(), (4, 420))

    def test_two_purchases_in_one_file_and_again(self):
        self.add(line("A1"), line("A2", 110))
        self.assertEqual(self.held(), (4, 420))
        self.assertEqual(self.add(line("A1"), line("A2", 110))["already there"], 2)
        self.assertEqual(self.held(), (4, 420))

    def test_partial_fills_of_one_order(self):
        self.add(line("ORD", 100, 1))
        self.assertEqual(self.preview(line("ORD", 101, 1))["matches"][0]["choice"], "keep")
        self.add(line("ORD", 101, 1))
        self.add(line("ORD", 100, 1), line("ORD", 101, 1))
        self.assertEqual(self.held(), (2, 201))

    def test_two_accounts(self):
        self.add(line("A1", account="one"))
        self.add(line("A1", account="two"))
        self.add(line("A1", account="one"))
        self.assertEqual(self.held(), (4, 400))

    def test_different_time_without_reference(self):
        self.add(line(time="09:00:00"))
        self.assertEqual(self.preview(line(time="15:30"))["matches"][0]["choice"], "keep")
        self.add(line(time="15:30"))
        self.add(line(time="09:00"))  # the same operation, written without seconds
        self.assertEqual(self.held(), (4, 400))

    def test_ambiguous_record_saved_by_the_previous_version(self):
        self.add(line())  # like 2.4.0: no reference, no time, no account
        for price, suggested in ((100, "skip"), (110, "keep")):
            found = self.preview(line("A2", price))["matches"][0]
            self.assertEqual((found["state"], found["choice"]), ("maybe", suggested))
            self.assertTrue(found["reason"])
        self.add(line("A2", 110), decisions={"0": "skip"})
        self.assertEqual(self.held(), (2, 200))

    def test_the_choice_of_the_user_wins(self):
        self.add(line())
        self.add(line(), decisions={"0": "keep"})
        self.assertEqual(self.held(), (4, 400))

    def test_a_skipped_match_learns_the_reference(self):
        self.add(line())
        self.add(line("A1"))  # skipped, and A1 is remembered
        self.add(line("A2", 100))
        self.assertEqual(self.held(), (4, 400))

    def test_a_certain_match_is_not_taken_by_a_doubtful_one(self):
        self.add(line("A1"))
        notes = self.add(line(price=110), line("A1"))
        self.assertEqual((notes["already there"], notes["operations"]), (1, 1))
        self.assertEqual(self.held(), (4, 420))

    def test_fee_difference_is_flagged(self):
        self.add(line())
        found = self.preview(line(amount=201, fee=1))["matches"][0]
        self.assertEqual((found["state"], found["choice"]), ("maybe", "skip"))

    def test_preview_shows_the_result_and_writes_nothing(self):
        self.add(line("A1"))
        r = self.preview(line("A2", 110))
        self.assertEqual([(x["symbol"], x["qty_before"], x["qty"], x["cost"]) for x in r["result"]], [("NVDA", 2, 4, 420)])
        self.assertEqual(self.held(), (2, 200))

    def test_stale_preview_is_refused(self):
        stamp = self.preview(line("A1"))["stamp"]
        self.add(line("A0", 90))
        with self.assertRaises(server.HTTPException) as caught:
            self.add(line("A1"), stamp=stamp)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(self.held(), (2, 180))

    def test_replace(self):
        self.add(line("A1"), line("A2", 110))
        r = self.preview(line("A3", 120), mode="replace")
        self.assertEqual((r["result"][0]["qty_before"], r["result"][0]["qty"]), (4, 2))
        self.add(line("A3", 120), mode="replace")
        self.assertEqual(self.held(), (2, 240))
        self.assertEqual(server.sql("select count(*) from trades")[0][0], 1)

    def test_interrupted_replacement_changes_nothing(self):
        self.add(line("A1"), line("A2", 110))
        saved = server.sql("select * from trades order by id")
        real = server.sql

        def broken(query, args=None):
            if query.startswith("insert into trades"):
                raise RuntimeError("disk full")
            return real(query, args)
        with mock.patch.object(server, "sql", broken), self.assertRaises(RuntimeError):
            self.add(line("A3", 120), mode="replace")
        self.assertEqual(self.held(), (4, 420))
        self.assertEqual(server.sql("select * from trades order by id"), saved)
        self.add(line("A4", 130))  # the database still works
        self.assertEqual(self.held(), (6, 680))

    def test_copy_made_by_the_previous_version_comes_back(self):
        self.add(line("A1"))
        old = {"positions": [], "watchlist": [], "trades": [[7, "Broker", "NVDA", "NVIDIA", "2026-10-05", "buy", 2, 200, 200, "EUR", 200]]}
        server.sql("delete from backups")
        server.sql("insert into backups values(1, ?)", [server.json.dumps(old)])
        server.restore_portfolio()
        self.assertEqual(server.sql("select id, ref from trades"), [(7, None)])


KILLED = """
import os, sys
sys.path.insert(0, {root!r}); sys.path.insert(0, {tests!r})
import test_reconcile as t
case = t.Reconcile()
case.setUp(); case.add(t.line("A1"), t.line("A2", 110))
real = t.server.sql
def die(query, args=None):
    if query.startswith("insert into trades"):
        os._exit(9)  # like a power cut in the middle of the writing
    return real(query, args)
t.server.sql = die
case.add(t.line("A3", 120), mode="replace")
"""


class Killed(unittest.TestCase):
    def test_program_killed_during_a_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "DESK_TEST_DATA": folder}
            code = KILLED.format(root=str(ROOT), tests=str(ROOT / "tests"))
            self.assertEqual(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, timeout=180).returncode, 9)
            look = f"import duckdb; db = duckdb.connect({str(Path(folder) / 'desk.duckdb')!r}); print(db.execute(\"select quantity, cost_eur from positions where platform='Broker'\").fetchall(), db.execute('select count(*) from trades').fetchone()[0])"
            out = subprocess.run([sys.executable, "-c", look], capture_output=True, text=True, timeout=60)
            self.assertEqual(out.stdout.strip(), "[(4.0, 420.0)] 2", out.stderr)


if __name__ == "__main__":
    unittest.main()
