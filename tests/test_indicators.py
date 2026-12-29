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

    def test_every_indicator_gives_one_value_per_candle_without_holes_of_arithmetic(self):
        # A flat price with no volume divides by zero in several formulas.
        lengths = self.run_js("""Object.entries(I.INDICATORS).filter(([, k]) => k.calc).map(([t, k]) => {
            const bars = Array.from({ length: 120 }, (_, i) => [i, 5, 5, 5, 5, 0, 1]), x = I.cleanIndicators([{ t }])[0];
            const lines = k.calc(bars, x);
            return [t, lines.every(l => l.length === 120 + (k.ahead?.(x) && l.length > 120 ? k.ahead(x) : 0)), lines.flat().every(v => v == null || Number.isFinite(v))]; })""")
        self.assertEqual([x for x in lengths if not (x[1] and x[2])], [])

    def test_channels_stochastic_and_the_lines_shifted_in_time(self):
        bars = [[i, i, i + 1, i - 1, i, 1, 1] for i in range(1, 11)]
        self.assertEqual(self.run_js(f"I.INDICATORS.donchian.calc({json.dumps(bars)}, {{ period: 3 }}).map(l => l.at(-1))"), [11, 9, 7])
        self.assertEqual(self.run_js(f"I.INDICATORS.stoch.calc({json.dumps(bars)}, {{ period: 3, smooth: 1, signal: 1 }})[0].at(-1)"), 75)
        cloud = self.run_js(f"I.INDICATORS.ichimoku.calc({json.dumps(bars)}, {{ conversion: 2, base: 3, span: 4, shift: 3 }})")
        self.assertEqual([len(l) for l in cloud], [10, 10, 12, 12, 10])
        self.assertEqual(cloud[4][-3:], [10, None, None])

    def test_the_days_ahead_skip_the_weekend_only_for_shares(self):
        week = json.dumps([["2026-12-31"], ["2027-01-01"]])
        self.assertEqual(self.run_js(f"I.futureTimes({week}, 2, {{ size: '1d' }})"), ["2027-01-04", "2027-01-05"])
        always = json.dumps([["2026-12-27"], ["2027-01-01"]])
        self.assertEqual(self.run_js(f"I.futureTimes({always}, 2, {{ size: '1d' }})"), ["2027-01-02", "2027-01-03"])
        self.assertEqual(self.run_js("I.futureTimes([[600]], 2, { intraday: true, step: 300 })"), [900, 1200])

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
