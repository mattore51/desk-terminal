import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"


def bars(name):
    text = (STATIC / name).read_text(encoding="utf-8")
    block = text[text.index("// bars:"):text.index("// end of bars")]
    return [line.strip().replace("panel.querySelector", "document.querySelector") for line in block.splitlines() if line.strip()]


class Curtain(unittest.TestCase):
    def test_curtain_starts_from_the_welcome_bars(self):
        self.assertEqual(bars("welcome.html"), bars("intro.js"))

    def test_page_loads_the_curtain_before_the_app(self):
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertLess(page.index('src="intro.js"'), page.index('src="app.js"'))

    def test_page_loads_the_phone_armour_before_the_intro(self):
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertLess(page.index('src="armor.js"'), page.index('src="intro.js"'))


if __name__ == "__main__":
    unittest.main()
