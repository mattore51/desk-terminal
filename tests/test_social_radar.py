import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from desk.social_radar import BlueSample, Radar, normalize_tradestie, direction, consecutive_deltas

NOW = 1_800_000_000


def event(seq, text="$NVDA bullish", at=NOW-10, op="create", rkey=None, did=None):
    return {"seq": seq, "operation": op, "collection": "app.bsky.feed.post",
            "did": did or f"did:plc:user{seq}", "rkey": rkey or f"r{seq}",
            "record": {"text": text, "createdAt": datetime.fromtimestamp(at, timezone.utc).isoformat()}}


class TradestieTest(unittest.TestCase):
    def test_normalize_is_not_percentage(self):
        rows = normalize_tradestie([{"ticker":"NVDA","no_of_comments":21,"sentiment":"Bullish","sentiment_score":0.5}])
        self.assertEqual(rows[0]["mentions"], 21)
        self.assertEqual(rows[0]["score"], .5)
        self.assertIsNone(rows[0]["bullish_pct"])
        self.assertIsNone(rows[0]["bearish_pct"])

    def test_invalid_and_duplicate_rows(self):
        rows = normalize_tradestie([{"ticker":"X","no_of_comments":5,"sentiment":"Bug","sentiment_score":999},
                                    {"ticker":"X","no_of_comments":3}, {"ticker":"<script>","no_of_comments":22},
                                    {"ticker":"Y","no_of_comments":-1}, {"ticker":"Z","no_of_comments":True}])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mentions"], 5)
        self.assertIsNone(rows[0]["score"])
        self.assertEqual(rows[0]["polarity"], "Unclear")

    def test_interval_growth_only_with_comparable_counts(self):
        old=[{"ticker":"A","mentions":20},{"ticker":"B","mentions":12}]
        now=[{"ticker":"A","mentions":35},{"ticker":"B","mentions":9},{"ticker":"C","mentions":30}]
        self.assertEqual(consecutive_deltas(now,old,{"A":10},True),({"A":15},{"A":50.0}))
        self.assertEqual(consecutive_deltas(now,old,{"A":1},True),({"A":15},{}))
        self.assertEqual(consecutive_deltas(now,old,{"A":10},False),({},{}))

    def test_empty_vs_invalid(self):
        self.assertEqual(normalize_tradestie([]), [])
        with self.assertRaises(ValueError):
            normalize_tradestie({"error": 429})
        with self.assertRaises(ValueError):
            normalize_tradestie([{"ticker":"foo"}])


class BlueTest(unittest.TestCase):
    def setUp(self):
        self.blue = BlueSample()
        self.blue.begin(NOW-1801)

    def test_count_duplicate_and_multi_ticker(self):
        e = event(1,"$NVDA $NVDA bullish; $AMD bearish")
        self.blue.ingest(e,NOW)
        self.blue.ingest(e,NOW)
        self.blue.ingest(event(2,"$NVDA $NVDA bullish; $AMD bearish"),NOW)
        rows, _, _ = self.blue.rows(NOW,900,True)
        self.assertEqual([(r["ticker"],r["mentions"]) for r in rows],[("AMD",1),("NVDA",1)])
        self.assertTrue(all(r["unclear"] == 1 for r in rows))
        self.assertTrue(all(r["bullish_pct"] is None for r in rows))

    def test_deletion_and_replay(self):
        self.blue.ingest(event(1),NOW)
        self.blue.ingest(event(2,op="delete",rkey="r1",did="did:plc:user1"),NOW)
        self.blue.ingest(event(1),NOW)
        self.assertEqual(self.blue.rows(NOW,900,True)[0],[])

    def test_update_changes_ticker_not_age(self):
        self.blue.ingest(event(1,at=NOW-400),NOW)
        self.blue.ingest(event(2,"$AMD bearish",op="update",rkey="r1",did="did:plc:user1"),NOW)
        rows = self.blue.rows(NOW,900,True)[0]
        self.assertEqual(rows[0]["ticker"],"AMD")
        self.assertEqual(list(self.blue.posts.values())[0]["at"], NOW-400)

    def test_incomplete_windows_suppress_growth(self):
        self.blue.begin(NOW-100)
        self.blue.ingest(event(1),NOW)
        rows, full, comp = self.blue.rows(NOW,900,True)
        self.assertFalse(full or comp)
        self.assertIsNone(rows[0]["growth_pct"])
        self.assertIsNone(rows[0]["previous_mentions"])

    def test_complete_reliable_denominator_and_growth(self):
        for i in range(1,11):
            self.blue.ingest(event(i,f"$NVDA bearish prior observation {i}",at=NOW-1000-i),NOW)
        for i in range(11,31):
            text = f"$NVDA {'bullish' if i < 21 else 'bearish' if i < 26 else 'uncertain'} sample {i}"
            self.blue.ingest(event(i,text),NOW)
        rows, full, comp = self.blue.rows(NOW,900,True)
        self.assertTrue(full and comp)
        r=rows[0]
        self.assertEqual((r["mentions"], r["authors"], r["previous_mentions"],r["growth_pct"]),(20,20,10,100.0))
        self.assertEqual((r["bullish_pct"],r["bearish_pct"],r["unclear_pct"]),(50,25,25))
        self.assertFalse(self.blue.rows(NOW,900,False)[1])

    def test_no_fake_sentiment_for_ambiguous_language(self):
        for text, tags in [("not bullish",["NVDA"]),("bullish or bearish",["NVDA"]),("bullish?",["NVDA"]),("bullish",["A","B"])]:
            self.assertEqual(direction(text,tags),"unclear")
        self.assertEqual(direction("bullish",["NVDA"]),"bullish")

    def test_candidate_extraction_and_no_raw_store(self):
        self.blue.ingest(event(1,"AI NVDA $NVDA. $BRK.B $aapl $ABCDEFQ"),NOW)
        rows = self.blue.rows(NOW,900,True)[0]
        self.assertEqual({r["ticker"] for r in rows},{"NVDA","AAPL"})
        raw=json.dumps(self.blue.posts)
        self.assertNotIn("did:plc:user1",raw)
        self.assertNotIn("$NVDA.",raw)

    def test_cap_detected(self):
        with patch("desk.social_radar.MAX_POSTS",1):
            self.blue.ingest(event(1),NOW)
            self.blue.ingest(event(2,"$AMD bearish"),NOW)
        self.assertTrue(self.blue.overflow)
        self.assertFalse(self.blue.rows(NOW,900,True)[1])


class RadarTest(unittest.TestCase):
    def test_start_off_and_invalid(self):
        r=Radar(clock=lambda:NOW)
        initial=r.overview()
        self.assertFalse(initial["tradestie"]["enabled"])
        self.assertFalse(initial["bluesky"]["enabled"])
        self.assertEqual(initial["x"]["status"],"not connected")
        with self.assertRaises(ValueError): r.set_enabled("x",True)
        with self.assertRaises(ValueError): r.set_enabled("bluesky","true")
        with self.assertRaises(ValueError): r.overview(1)

    def test_shared_activation_and_stop(self):
        import time
        radar=Radar(fetch=lambda d:normalize_tradestie([{"ticker":"TEST","no_of_comments":42}]))
        radar.set_enabled("tradestie",True)
        for _ in range(50):
            if radar.overview()["tradestie"]["status"]=="ready": break
            time.sleep(.01)
        self.assertEqual(radar.overview()["tradestie"]["rows"][0]["mentions"],42)
        thread=radar.threads["tradestie"]
        radar.set_enabled("tradestie",True)
        self.assertIs(radar.threads["tradestie"],thread)
        radar.set_enabled("tradestie",False)
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(radar.overview()["tradestie"]["rows"],[])

if __name__=="__main__":
    unittest.main()
