"""Calendar boundaries consumed by Home's US trading timeline."""
from datetime import datetime
import unittest
from unittest.mock import patch

from desk import nyse


def calendar_on(day):
    with patch.object(nyse, "datetime", wraps=datetime) as clock:
        clock.now.return_value = datetime.fromisoformat(day).replace(tzinfo=nyse.NY)
        return nyse.calendar()


class Sessions(unittest.TestCase):
    def test_long_weekend_keeps_previous_close(self):
        sessions = calendar_on("2027-01-18")["sessions"]
        self.assertEqual([x["date"] for x in sessions[:2]], ["2027-01-15", "2027-01-19"])

    def test_new_year_keeps_the_previous_session_only_in_the_timeline(self):
        result = calendar_on("2027-01-03")
        self.assertEqual(result["sessions"][0]["date"], "2026-12-31")
        self.assertEqual(result["sessions"][1]["date"], "2027-01-04")
        self.assertEqual(sorted(result["sources"]), [2027, 2028, 2029])
        self.assertFalse(any(d.startswith("2026") for d in result["days"]))

    def test_short_day_and_holiday(self):
        before, after = calendar_on("2027-11-25")["sessions"][:2]
        self.assertEqual(before["date"], "2027-11-24")
        self.assertEqual(after["date"], "2027-11-26")
        self.assertEqual(datetime.fromtimestamp(after["close"], nyse.NY).hour, 13)
        self.assertEqual(datetime.fromtimestamp(after["post"], nyse.NY).hour, 17)

    def test_sunday_overnight_uses_mondays_new_york_offset(self):
        for sunday in ("2027-03-14", "2027-11-07"):
            monday = calendar_on(sunday)["sessions"][1]
            start = datetime.fromtimestamp(monday["pre"] - 7 * 3600, nyse.NY)
            self.assertEqual(start.isoformat()[:16], sunday + "T21:00")
