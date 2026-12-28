"""The prompt of the import guide must produce files that the importer understands."""
import re
import unittest
from datetime import date
from pathlib import Path

from desk import importer

APP = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")


class Guide(unittest.TestCase):
    def test_header_of_the_prompt_is_read_without_help(self):
        header = re.search(r"exactly this header:\n(.+)\n", APP).group(1)
        rows = [
            '2026-01-05,09:30,buy,US67066G1040,,"NVIDIA, Corp",2,250.50,A1',
            "2026-02-05,,sell,US67066G1040,,NVIDIA,0.500,80.00,",
            "2026-03-01,,sell,DE000FD837J7,,Some turbo,10,0.01,",
        ]
        d = importer.parse("\n".join([header, *rows]).encode())
        self.assertEqual(d["kind"], "operations")
        self.assertEqual(d["skipped"], {})
        first, second, third = d["entries"]
        self.assertEqual((first["date"], first["side"], first["quantity"], first["amount"], first["currency"]),
                         (date(2026, 1, 5), "buy", 2.0, 250.5, "EUR"))
        self.assertEqual((second["side"], second["quantity"], second["amount"]), ("sell", 0.5, 80.0))
        self.assertEqual(third["amount"], 0.01)


if __name__ == "__main__":
    unittest.main()
