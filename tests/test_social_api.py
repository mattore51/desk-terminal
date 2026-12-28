"""Social Radar routes through the application's real local-access middleware.

Synthetic provider fixture, disposable database and no live social requests.
"""
import os
import tempfile
import sys
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

FOLDER = tempfile.TemporaryDirectory()
if "server" not in sys.modules:
    os.environ["DESK_DATA"] = FOLDER.name
import server
from desk.social_radar import Radar, normalize_tradestie


class SocialApi(unittest.TestCase):
    def setUp(self):
        self.radar = Radar(fetch=lambda day: normalize_tradestie([
            {"ticker": "TEST", "no_of_comments": 42, "sentiment": "Bullish",
             "sentiment_score": .25}
        ]))
        self.override = patch.object(server, "RADAR", self.radar)
        self.override.start()
        self.client = TestClient(server.app, base_url=server.URL, headers={"X-Desk": "1"})

    def tearDown(self):
        for provider in self.radar.stops:
            self.radar.set_enabled(provider, False)
            self.radar.threads[provider].join(timeout=1)
        self.client.close()
        self.override.stop()

    def test_routes_require_local_host_and_desk_header(self):
        with TestClient(server.app, base_url=server.URL) as client:
            self.assertEqual(client.get("/api/social/overview").status_code, 403)
            self.assertEqual(client.post("/api/social/source", json={
                "source": "tradestie", "enabled": True}).status_code, 403)
        self.assertEqual(self.client.get("/api/social/overview",
            headers={"Host": "untrusted.invalid"}).status_code, 403)
        self.assertFalse(self.radar.overview()["tradestie"]["enabled"])

    def test_invalid_source_and_window_do_not_start_collectors(self):
        self.assertEqual(self.client.get("/api/social/overview?window=42").status_code, 400)
        for payload in ({"source": "x", "enabled": True},
                        {"source": "tradestie", "enabled": "true"}):
            self.assertEqual(self.client.post("/api/social/source", json=payload).status_code, 400)
        self.assertEqual(self.radar.threads, {})

    def test_explicit_start_stop_and_provider_score_through_api(self):
        before = self.client.get("/api/social/overview").json()
        self.assertFalse(before["tradestie"]["enabled"])
        self.assertFalse(before["bluesky"]["enabled"])
        response = self.client.post("/api/social/source", json={
            "source": "tradestie", "enabled": True})
        self.assertEqual(response.status_code, 200)
        for _ in range(50):
            active = self.client.get("/api/social/overview").json()
            if active["tradestie"]["status"] == "ready":
                break
            time.sleep(.02)
        self.assertEqual(active["tradestie"]["rows"][0]["mentions"], 42)
        self.assertEqual(active["tradestie"]["rows"][0]["score"], .25)
        self.assertIsNone(active["tradestie"]["rows"][0]["bullish_pct"])
        self.assertFalse(active["bluesky"]["enabled"])
        self.assertEqual(active["x"]["status"], "not connected")
        stopped = self.client.post("/api/social/source", json={
            "source": "tradestie", "enabled": False}).json()
        self.assertFalse(stopped["tradestie"]["enabled"])
        self.assertEqual(stopped["tradestie"]["rows"], [])
