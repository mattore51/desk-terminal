import json
import shutil
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "static" / "indicators.js"


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class Indicators(unittest.TestCase):
    def run_js(self, expression):
        code = f"const I = require({json.dumps(str(SCRIPT))}); console.log(JSON.stringify({expression}))"
        return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)

    def test_averages_wait_for_their_history(self):
        self.assertEqual(self.run_js("I.sma([1, 2, 3, 4, 5], 3)"), [None, None, 2, 3, 4])
        self.assertEqual(self.run_js("I.ema([1, 2, 3, 4, 5], 3)"), [None, None, 2, 3, 4])

    def test_rsi_of_a_series_that_only_rises_or_only_falls(self):
        for step, expected in ((1, 100), (-1, 0), (0, 50)):
            bars = [[i, 0, 0, 0, 100 + step * i, 1] for i in range(10)]
            self.assertEqual(self.run_js(f"I.INDICATORS.rsi.calc({json.dumps(bars)}, {{ period: 3 }})[0].at(-1)"), expected)

    def test_vwap_starts_again_at_each_session(self):
        bars = [[0, 10, 10, 10, 10, 1, 1], [1, 20, 20, 20, 20, 3, 1], [2, 30, 30, 30, 30, 5, 2], [3, 40, 40, 40, 40, 5]]
        self.assertEqual(self.run_js(f"I.INDICATORS.vwap.calc({json.dumps(bars)})[0]"), [10, 17.5, 30, 35])

    def test_a_saved_list_is_made_safe(self):
        saved = [{"t": "sma", "period": "9999", "color": "red", "width": 9}, {"t": "nope"}, None,
                 {"t": "volume"}, {"t": "volume"}, {"t": "toString"}]
        self.assertEqual(self.run_js(f"I.cleanIndicators({json.dumps(saved)})"),
                         [{"t": "sma", "period": 500, "color": "#7ab8ff", "width": 1}, {"t": "volume"}])

    def test_the_standard_chart_is_the_one_before_indicators(self):
        self.assertEqual(self.run_js("I.cleanIndicators(I.STANDARD_INDICATORS).filter(x => I.indicatorShows(x, true)).map(x => x.t)"), ["volume"])
        self.assertEqual(self.run_js("I.cleanIndicators(I.STANDARD_INDICATORS).map(I.indicatorLabel)"), ["Volume", "SMA 50", "SMA 200"])


if __name__ == "__main__":
    unittest.main()
