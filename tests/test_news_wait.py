import os
import tempfile
import time
import unittest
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


if __name__ == "__main__":
    unittest.main()
