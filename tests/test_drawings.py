import json
import shutil
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "static" / "draw.js"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class DrawingMaths(unittest.TestCase):
    def run_js(self, expression):
        code = SCRIPT.read_text(encoding="utf-8") + f"\nprocess.stdout.write(JSON.stringify({expression}))"
        # draw.js reads the saved style at load time and copes with there being no browser.
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_a_point_keeps_its_time_between_candle_sizes(self):
        # Candles 100 s apart, 10 px apart: a time in between lands in between, and empty slots follow the last one.
        self.assertEqual(self.run_js("[timeToX(150,[100,200],[0,10],100,10), timeToX(400,[100,200],[0,10],100,10), timeToX(0,[100,200],[0,10],100,10)]"), [5, 30, -10])
        self.assertEqual(self.run_js("[xToTime(4,[100,200],[0,10],100,10), xToTime(6,[100,200],[0,10],100,10), xToTime(31,[100,200],[0,10],100,10), xToTime(-9,[100,200],[0,10],100,10)]"), [100, 200, 400, 0])

    def test_ruler(self):
        down = self.run_js("measure([0, 200], [90000, 150], 3)")
        self.assertFalse(down["up"])
        self.assertEqual(down["price"], "−50.00 (−25.00%)")
        self.assertEqual(down["time"], "3 bars, 1d 1h")

    def test_what_a_press_takes_hold_of(self):
        box = "'rect', {x:0,y:0}, {x:100,y:50}"
        self.assertEqual(self.run_js(f"[grab({box}, {{x:50,y:25}}, 8, false), grab({box}, {{x:50,y:25}}, 8, true), grab({box}, {{x:100,y:0}}, 8, true), grab({box}, {{x:50,y:2}}, 8, false)]"),
                         [None, "all", 3, "all"])
        self.assertEqual(self.run_js("grab('line', {x:0,y:0}, {x:100,y:100}, {x:60,y:40}, 8, false)"), None)


if __name__ == "__main__":
    unittest.main()
