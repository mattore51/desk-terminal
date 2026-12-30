import unittest

from desk import tradingview


class SymbolTests(unittest.TestCase):
    def of(self, s, exchange=None):
        return tradingview.chart(s, exchange)["symbol"]

    def test_us_shares_use_their_exchange(self):
        self.assertEqual(self.of("NVDA", "NMS"), "NASDAQ:NVDA")
        self.assertEqual(self.of("BRK-B", "NYQ"), "NYSE:BRK.B")
        self.assertEqual(self.of("SPY", "PCX"), "AMEX:SPY")

    def test_european_listings_keep_their_market(self):
        self.assertEqual(self.of("ENI.MI"), "MIL:ENI")
        self.assertEqual(self.of("SAP.DE"), "XETR:SAP")
        self.assertEqual(self.of("NOVO-B.CO"), "OMXCOP:NOVO_B")
        self.assertIn("end-of-day", tradingview.chart("ENI.MI")["note"])

    def test_indices_commodities_money(self):
        self.assertEqual(self.of("^GSPC"), "FOREXCOM:SPXUSD")
        self.assertEqual(self.of("GC=F"), "TVC:GOLD")
        self.assertEqual(self.of("BTC-USD"), "CRYPTO:BTCUSD")
        self.assertEqual(self.of("BTC-EUR"), "COINBASE:BTCEUR")
        self.assertEqual(self.of("EURUSD=X"), "FX_IDC:EURUSD")
        self.assertEqual(self.of("JPY=X"), "FX_IDC:USDJPY")

    def test_never_guesses(self):
        for s in ("VOD.L", "7203.T", "^VIX", "^TNX", "HG=F", "ABC"):
            self.assertIsNone(self.of(s), s)
        self.assertIsNone(self.of("ABC", "XYZ"))


if __name__ == "__main__":
    unittest.main()
