import unittest

from desk import xray


class StandInTest(unittest.TestCase):
    def test_coin_behind_an_isin(self):
        self.assertEqual(xray.stand_in("GB00BLD4ZL17.SG", "CoinShares Physical Bitcoin"), "BTC*")
        self.assertEqual(xray.stand_in("CH1209763130.SG", "21shares Ethereum Core ETP"), "ETH*")

    def test_underlying_of_a_certificate(self):
        self.assertEqual(xray.stand_in("DE000BB4LL58", "NVIDIA Short 190,33 Turbo", "NVDA"), "NVDA*")

    def test_real_tickers_and_unknown_ones_are_left_alone(self):
        self.assertIsNone(xray.stand_in("XGDU.DE", "Gold ETC"))
        self.assertIsNone(xray.stand_in("IT0005580045", "Buono del Tesoro"))


if __name__ == "__main__":
    unittest.main()
