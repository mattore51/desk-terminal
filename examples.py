"""Famous model portfolios, to see the terminal at work before adding real data.

The weights are the published ones. The funds are European UCITS funds (and a gold ETC) listed in euro
that come close to each asset class. They are examples, not advice.
"""
START = 10_000  # euro
YEARS = (1, 5, 10)  # how long ago it was invested; the first one is the default

WORLD = ("EUNL.DE", "iShares Core MSCI World", "World shares")
SP500 = ("SXR8.DE", "iShares Core S&P 500", "US shares")
SMALL = ("ZPRV.DE", "SPDR MSCI USA Small Cap Value Weighted", "US small value shares")
BONDS = ("EUNA.DE", "iShares Core Global Aggregate Bond EUR Hedged", "World bonds")
SHORT = ("IUSU.DE", "iShares $ Treasury Bond 1-3yr", "Short US Treasuries")
MIDDLE = ("IUSM.DE", "iShares $ Treasury Bond 7-10yr", "Intermediate US Treasuries")
LONG = ("IS04.DE", "iShares $ Treasury Bond 20+yr", "Long US Treasuries")
GOLD = ("4GLD.DE", "Xetra-Gold", "Gold")
GOODS = ("SXRS.DE", "iShares Diversified Commodity Swap", "Commodities")

# Funds too young for the longest periods, and an older one close to each for the dates before they existed.
OLDER = {
    "EUNA.DE": ("DBZB.DE", "Xtrackers Global Government Bond EUR Hedged", "World bonds"),
    "SXRS.DE": ("EXXY.DE", "iShares Diversified Commodity Swap (DE)", "Commodities"),
}

EXAMPLES = {
    "buffett": ("Warren Buffett 90/10", "The mix he described for his wife's inheritance: almost everything in a cheap S&P 500 fund.", [(SP500, 90), (SHORT, 10)]),
    "sixty": ("Classic 60/40", "The traditional balance between shares and bonds, often used as a yardstick.", [(WORLD, 60), (BONDS, 40)]),
    "butterfly": ("Golden Butterfly", "By Tyler of Portfolio Charts: the Permanent Portfolio with a push from small companies.", [(SP500, 20), (SMALL, 20), (LONG, 20), (SHORT, 20), (GOLD, 20)]),
    "weather": ("All Weather", "The version of Ray Dalio's idea made popular by Tony Robbins, built to face any economy.", [(SP500, 30), (LONG, 40), (MIDDLE, 15), (GOLD, 7.5), (GOODS, 7.5)]),
    "permanent": ("Permanent Portfolio", "By Harry Browne: four equal parts, one for each phase of the economy.", [(SP500, 25), (LONG, 25), (GOLD, 25), (SHORT, 25)]),
}
