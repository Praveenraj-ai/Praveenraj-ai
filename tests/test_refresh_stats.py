import unittest
from datetime import datetime, timezone
from xml.etree import ElementTree
from scripts.refresh_stats import public_metrics, event_counts, stats_svg, activity_svg

class StatsTests(unittest.TestCase):
    def test_public_owned_deduplicated(self):
        user = {"login": "praveenraj-ai", "followers": 7}
        public = {"id": 1, "private": False, "owner": {"login": "Praveenraj-ai"}, "stargazers_count": 4}
        private = {**public, "id": 2, "private": True, "stargazers_count": 999}
        other = {**public, "id": 3, "owner": {"login": "another"}, "stargazers_count": 99}
        self.assertEqual(public_metrics(user, [public, public, private, other]), (1, 4, 7))

    def test_wrong_account_rejected(self):
        with self.assertRaises(ValueError):
            public_metrics({"login":"other","followers":0}, [])

    def test_event_filter(self):
        now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        a = {"id":"1", "public":True, "created_at":"2026-12-23T00:00:00Z"}
        b = {**a, "id":"2", "public":False}
        c = {**a, "id":"3", "created_at":"2026-11-01T00:00:00Z"}
        days, counts = event_counts([a, a, b, c], now)
        self.assertEqual(len(days), 28)
        self.assertEqual(sum(counts), 1)
        self.assertEqual(counts[-1], 1)
        ElementTree.fromstring(activity_svg(days, counts, "TEST"))

    def test_placeholders_and_render(self):
        self.assertIn("Pending first successful refresh", stats_svg())
        self.assertIn("Awaiting first successful", activity_svg())
        for svg in (stats_svg(), activity_svg(), stats_svg((1,2,3), "TEST")):
            ElementTree.fromstring(svg)

if __name__ == "__main__":
    unittest.main()
