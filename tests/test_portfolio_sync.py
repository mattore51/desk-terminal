"""Private repository sync, entirely synthetic and offline."""
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

FOLDER = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.setdefault("DESK_DATA", FOLDER.name)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "android/app/src/main/python"))
import server
import portfolio_sync as sync
from test_export_restore import FILE

DATA = {
    "summary": """broker,invested_eur,cash_eur,closed_pnl_eur
Bank,60,35,3
Total,60,35,3
""",
    "positions": """broker,name,quantity,isin,category,invested_eur,last_price_eur,price_date,quantity_checked_on
Bank,Test stock,3,XX0000001000,Stock,60,21,2025-01-03,2025-01-04
""",
    "transactions": """broker,name,quantity,isin,date,side,type,total_eur
Bank,Test stock,2,XX0000001000,,Buy,Opening balance,40
Bank,Test stock,2,XX0000001000,2025-01-01,Buy,Order,40
Bank,Test stock,1,XX0000001000,2025-01-03,Sell,Order,25
""",
    "closed_positions": """broker,name,quantity,isin,sold_on,result_eur
Bank,Test stock,1,XX0000001000,2025-01-03,5
Bank,Test future,,,2025-01-03,-2
""",
}


class GitHubSync(unittest.TestCase):
    def setUp(self):
        self.files = DATA.copy()
        self.head = "a" * 40
        self.private = True
        self.direction = "ahead"
        port = copy.deepcopy(FILE)
        port["data"]["positions"].append(dict(port["data"]["positions"][0], platform="Other"))
        port["data"]["holdings"].append(dict(port["data"]["holdings"][0], id=2, kind="bond"))
        server.import_export_file(port)
        server.put_setting(sync.STATE, "")
        self.before = server.export_portfolio()
        look = patch.object(server, "listing", return_value=("NEW", "Test stock", True))
        look.start()
        self.addCleanup(look.stop)

    def fake(self, repo, token, endpoint="", raw=False):
        if not endpoint:
            return {"private": self.private}
        if endpoint == "/branches/main":
            return {"commit": {"sha": self.head}}
        if endpoint.startswith("/compare/"):
            return {"status": self.direction}
        self.assertTrue(raw)
        self.assertTrue(endpoint.endswith("?ref=" + self.head))
        return self.files[endpoint.split("/")[-1].split(".")[0]]

    def check(self, manual=True):
        with patch.object(sync, "fetch", self.fake):
            return sync.check(server, "example/demo", "test", "link", manual)

    def test_selective_sync_and_undo(self):
        with self.assertRaises(sync.Refused):
            self.check(False)
        plan = self.check()
        self.assertTrue(plan.message)
        self.assertEqual(self.before["data"], server.export_portfolio()["data"])
        plan.apply()
        after = server.export_portfolio()
        for table in ("alerts", "watchlist", "holding_since"):
            self.assertEqual(after["data"][table], self.before["data"][table])
        for k in ("preferences", "drawings"):
            self.assertEqual(after[k], self.before[k])
        self.assertEqual({r["platform"]: r["quantity"] for r in after["data"]["positions"]}, {"Other": 2, "Bank": 3})
        self.assertEqual(len(after["data"]["trades"]), 2)
        self.assertEqual({r["kind"]: r["amount"] for r in after["data"]["holdings"]}, {"cash": 35, "closed": -2, "bond": 100})
        self.assertIsNone(self.check(False))
        self.head = "b" * 40
        self.files["summary"] = DATA["summary"].replace(",35,", ",37,")
        next_plan = self.check(False)
        self.assertFalse(next_plan.message)
        next_plan.apply()
        self.assertEqual(server.sql("select amount from holdings where kind='cash'"), [(37,)])
        self.assertEqual(after["data"]["alerts"], server.export_portfolio()["data"]["alerts"])
        server.restore_portfolio()
        self.assertEqual(server.sql("select amount from holdings where kind='cash'"), [(35,)])
        with self.assertRaises(sync.Refused):
            self.check(False)

    def test_rejects_bad_sources_before_writing(self):
        for name, old, bad in [
            ("positions", ",3,", ",4,"), ("positions", ",60,", ",NaN,"),
            ("transactions", ",25", ",27"), ("closed_positions", ",-2", ",-5"),
            ("summary", "Total,60", "Total,61"), ("positions", "Test stock", "<bad>"),
            ("summary", "Bank", "Other"), ("transactions", "Opening balance", "Order")
        ]:
            self.files = DATA.copy()
            self.files[name] = self.files[name].replace(old, bad)
            with self.subTest(name=name, old=old), self.assertRaises(sync.Refused):
                self.check()
        self.files = DATA.copy()
        self.private = False
        with self.assertRaises(sync.Refused):
            self.check()
        self.assertEqual(server.export_portfolio()["data"], self.before["data"])

    def test_unrelated_commit_spares_backups(self):
        self.check().apply()
        saved = server.sql("select saved from backups order by saved")
        self.head = "c" * 40
        self.assertIsNone(self.check(False))
        self.assertEqual(saved, server.sql("select saved from backups order by saved"))

    def test_all_sold_requires_review(self):
        self.check().apply()
        self.head = "c" * 40
        self.files["positions"] = DATA["positions"].splitlines()[0]
        self.files["transactions"] += "Bank,Test stock,3,XX0000001000,2025-01-04,Sell,Order,60\n"
        self.files["closed_positions"] += "Bank,Test stock,3,XX0000001000,2025-01-04,0\n"
        self.files["summary"] = DATA["summary"].replace(",60,", ",0,")
        with self.assertRaises(sync.Refused):
            self.check(False)
        self.assertIn("closes all", self.check().message)

    def test_conflict_and_rewind(self):
        plan = self.check()
        server.sql("update positions set quantity=4 where platform='Bank'")
        with self.assertRaises(sync.Refused):
            plan.apply()
        self.check().apply()
        self.head = "b" * 40
        server.sql("update positions set quantity=5 where platform='Bank'")
        with self.assertRaises(sync.Refused):
            self.check(False)
        self.assertIn("Local", self.check().message)
        self.direction = "behind"
        with self.assertRaises(sync.Refused):
            self.check()

    def test_rollback_and_offline(self):
        plan = self.check()
        with patch.object(server, "put_setting", side_effect=OSError("disk full")), self.assertRaises(OSError):
            plan.apply()
        self.assertEqual(server.export_portfolio()["data"], self.before["data"])
        with patch.object(sync, "fetch", side_effect=OSError("offline")), patch("desk_android.server", server):
            self.assertIn("Cannot read", sync.preview("example/demo", "test", "link", True))
        self.assertFalse(server.setting(sync.STATE))

    def test_redirect_and_host_rejected(self):
        token = "github_pat_" + "X" * 22
        with patch.object(sync.requests.Session, "get") as get:
            get.return_value.__enter__.return_value.status_code = 302
            for repo in ("example/demo", "example/../demo", "https://example.invalid", "example/demo?bad"):
                with self.assertRaises(sync.Refused):
                    sync.fetch(repo, token)
            self.assertEqual(get.call_count, 1)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            self.assertEqual(get.call_args.args[0], "https://api.github.com/repos/example/demo")
