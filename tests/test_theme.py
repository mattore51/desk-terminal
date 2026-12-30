import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"


class Theme(unittest.TestCase):
    def test_every_background_picture_is_shipped(self):
        names = set(re.findall(r"url\(([\w-]+\.webp)\)", (STATIC / "style.css").read_text(encoding="utf-8")))
        self.assertTrue(names)
        for name in names:
            self.assertTrue((STATIC / name).is_file(), name)

    def test_gold_is_the_default_and_the_blue_default_moves_over_once(self):
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("colours: 'gold'", app)
        self.assertIn("if (prefs.colours === 'blue') prefs.colours = 'gold'; prefs.goldPlan = 1;", app)
        self.assertIn("goldPlan: prefs.goldPlan", app)


if __name__ == "__main__":
    unittest.main()
