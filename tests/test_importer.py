"""Run with: python -m unittest discover tests   (invented data, no network)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from desk import importer

EUROPEAN = """date;status;reference;description;assetType;type;isin;shares;price;amount;fee;currency
2026-10-05;Executed;A1;NVIDIA;Security;Buy;US67066G1040;2;150,50;-301,00;0,99;EUR
2026-10-06;Cancelled;A2;NVIDIA;Security;Buy;US67066G1040;5;150,50;-752,50;0,99;EUR
2026-11-02;Executed;A4;NVIDIA;Security;Sell;US67066G1040;1;170,00;170,00;0,99;EUR
2026-11-03;Executed;A5;Deposit;Cash;Deposit;;;;1.000,00;0,00;EUR
"""
AMERICAN = """Run Date,Action,Symbol,Description,Quantity,Price,Amount,Currency
10/15/2026,YOU BOUGHT,AAPL,APPLE INC,10,"$250.00","($2,500.00)",USD
11/16/2026,YOU SOLD,AAPL,APPLE INC,-4,"$260.00","$1,040.00",USD
"""
ITALIAN = """Conto di prova;;;;;;
Data operazione;Tipo operazione;Isin;Descrizione;Quantita;Importo euro;Riferimento ordine
03-12-2026;Acquisto;IE00BK5BQT80;FONDO MONDIALE;10;-1.200,00;R1
03-12-2026;Commissioni;IE00BK5BQT80;FONDO MONDIALE;0;-5,00;R1
04-12-2026;Acquisto;;MICRO DAX FUT MAR26;1;-1.850,00;R2
"""


class Importer(unittest.TestCase):
    def read(self, text):
        return importer.parse(text.encode())

    def test_european(self):
        d = self.read(EUROPEAN)
        self.assertEqual([(e["side"], e["quantity"], round(e["amount"], 2)) for e in d["entries"]], [("buy", 2, 301.99), ("sell", 1, 169.01)])
        self.assertEqual(sum(d["skipped"].values()), 2)

    def test_american(self):
        d = self.read(AMERICAN)
        self.assertEqual([(str(e["date"]), e["side"], e["quantity"], e["amount"], e["currency"]) for e in d["entries"]],
                         [("2026-10-15", "buy", 10, 2500, "USD"), ("2026-11-16", "sell", 4, 1040, "USD")])

    def test_fee_on_its_own_row_and_futures(self):
        d = self.read(ITALIAN)
        self.assertEqual([(str(e["date"]), e["amount"]) for e in d["entries"]], [("2026-12-03", 1205)])

    def test_holdings(self):
        d = self.read("Name\tISIN\tAnzahl\tEinstandskurs\tWert\nFund\tIE00BK5BQT80\t12,5\t110,20\t1.700,00\n")
        self.assertEqual((d["kind"], d["entries"][0]["amount"], d["entries"][0]["price"]), ("holdings", 1377.5, 136))

    def test_unknown_columns_can_be_named(self):
        text = "foo,bar,baz\nApple,3,200\n"
        self.assertIsNone(self.read(text)["kind"])
        d = importer.parse(text.encode(), {"name": 0, "quantity": 1, "average": 2})
        self.assertEqual(d["entries"][0]["amount"], 600)

    def test_trades_without_a_date_are_not_taken_as_holdings(self):
        self.assertIsNone(self.read("Action,Symbol,Quantity,Price\nBuy,AAPL,2,100\nSell,AAPL,1,110\n")["kind"])

    def test_unreadable(self):
        for data in (b"%PDF-1.4", b"\xd0\xcf\x11\xe0xx", b"PK\x03\x04broken", b"hello"):
            with self.assertRaises(importer.Unreadable):
                importer.parse(data)


if __name__ == "__main__":
    unittest.main()
