import os
import tempfile
import time
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("DESK_DATA", tempfile.mkdtemp())
import server


class NewsWaitTest(unittest.TestCase):
    def setUp(self):
        self.pool = ThreadPoolExecutor(4)
        self.addCleanup(self.pool.shutdown)

    def job(self, seconds, items):
        return self.pool.submit(lambda: time.sleep(seconds) or items)

    def test_a_slow_source_does_not_hold_up_the_others(self):
        start = time.monotonic()
        items, late = server.gathered({"fast": self.job(0, [1]), "slow": self.job(0.6, [2])}, 0.1, 2)
        self.assertEqual((items, late), ([1], 1))
        self.assertLess(time.monotonic() - start, 0.5)

    def test_it_waits_longer_while_nothing_has_arrived(self):
        items, late = server.gathered({"empty": self.job(0, []), "slow": self.job(0.3, [2])}, 0.1, 2)
        self.assertEqual((items, late), ([2], 0))

    def test_a_source_still_running_keeps_its_previous_headlines(self):
        server._cache["slow"] = (0, ["before"])
        self.addCleanup(server._cache.pop, "slow")
        items, late = server.gathered({"fast": self.job(0, ["new"]), "slow": self.job(0.6, ["after"])}, 0.1, 2)
        self.assertEqual((sorted(items), late), (["before", "new"], 1))

    def test_my_news_keeps_article_tags_and_late_count(self):
        item = {"title": "NVIDIA extends operations", "text": "", "symbols": ["AAPL"]}
        with patch.object(server, "followed", return_value={"AAPL": "Apple", "NVDA": "NVIDIA"}),              patch.object(server, "leaders", return_value={}),              patch.object(server, "news_words", return_value={}),              patch.object(server, "switched_off", return_value=set()),              patch.object(server, "gathered", return_value=([item], 2)),              patch.object(server.share_pool, "submit"):
            items, late = server.my_news()
        self.assertEqual(late, 2)
        self.assertEqual(set(items[0]["symbols"]), {"AAPL", "NVDA"})

    def test_feed_fast_path_retains_article_tags(self):
        item = {"title": "Markets", "text": "The deal goes to NVIDIA.", "symbols": []}
        with patch.object(server, "followed", return_value={"NVDA": "NVIDIA"}),              patch.object(server, "leaders", return_value={}),              patch.object(server, "news_words", return_value={}),              patch.object(server, "switched_off", return_value=set()),              patch.object(server, "gathered", return_value=([item], 2)),              patch.object(server.feed_pool, "submit"):
            items, late = server.headlines()
        self.assertEqual(late, 2)
        self.assertEqual(items[0]["symbols"], ["NVDA"])
        self.assertIn("text", item)


if __name__ == "__main__":
    unittest.main()
