import unittest

from desk import tickers

FOLLOWED = {"NVDA": "NVIDIA Corporation", "TSLA": "Tesla, Inc.", "META": "Meta Platforms, Inc.", "PLTR": "Palantir Technologies Inc.",
            "V": "Visa Inc.", "ENI.MI": "Eni S.p.A.", "ON": "ON Semiconductor Corporation", "BTC-EUR": "Bitcoin EUR",
            "SPYL.DE": "SPDR S&P 500 UCITS ETF", "GM": "General Motors Company", "AAPL": "Apple Inc."}


def found(title, text="", people=None, own=None):
    return tickers.find(tickers.rules(FOLLOWED, people, own), title, text)


class TickerNews(unittest.TestCase):
    def test_company_symbol_brand_and_person(self):
        for title, symbol in [("Nvidia's new chip", "NVDA"), ("NVDA jumps 5%", "NVDA"), ("Why $TSLA fell", "TSLA"),
                              ("Musk unveils a robot", "TSLA"), ("Instagram adds shopping", "META"), ("Palantir wins contract", "PLTR"),
                              ("Visa Inc. raises its dividend", "V"), ("Card firm (V) beats estimates", "V"), ("ENI finds more gas", "ENI.MI"),
                              ("Bitcoin tops a record", "BTC-EUR"), ("Onsemi rival (NASDAQ: ON) slides", "ON"), ("GM recalls trucks", "GM"),
                              ("NVIDIA AND APPLE RALLY", "AAPL")]:
            self.assertIn(symbol, found(title), title)

    def test_several_tickers(self):
        self.assertEqual(found("Apple and Nvidia lead as Jensen Huang meets Tim Cook"), {"AAPL", "NVDA"})

    def test_first_lines_of_the_article(self):
        self.assertEqual(found("A chip deal nobody saw coming", "The order goes to NVIDIA, people said."), {"NVDA"})

    def test_ordinary_words_get_nothing(self):
        for title in ["Visa rules change for students", "Stocks rise on Tuesday", "The meta question of markets", "An apple a day",
                      "General election moves motors", "Semiconductors: what is ON the agenda", "S&P 500 ends higher"]:
            self.assertEqual(found(title), set(), title)

    def test_leaders_and_own_words(self):
        rows = [{"name": "Mr. Jen-Hsun  Huang", "title": "Founder, CEO & President"}, {"name": "Ms. Colette M. Kress", "title": "Executive VP & CFO"}, {"name": "Mr. Bradford L. Smith LCA", "title": "Vice Chair & President"}]
        self.assertEqual(tickers.officers(rows), ["Jen-Hsun Huang", "Bradford Smith"])
        self.assertEqual(found("Alex Smith buys more", people={"PLTR": ["Alex Smith"]}), {"PLTR"})
        self.assertEqual(found("The index fund hits a record high", own={"SPYL.DE": "index fund, spyl"}), {"SPYL.DE"})
        self.assertEqual(found("Cybercab is here", own={"TSLA": "cybercab"}), {"TSLA"})


if __name__ == "__main__":
    unittest.main()
