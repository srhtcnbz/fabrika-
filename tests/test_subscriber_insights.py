import unittest

from fabrika.analytics import prompt_block, subscriber_leaders


def video(title, views=1000, subs=2, age=24):
    return dict(title=title, views=50000, analytics_views=views, subs=subs,
                age_h=age, per_day=100)


class SubscriberTests(unittest.TestCase):
    def test_same_period_and_ranking(self):
        rows = subscriber_leaders({"a": video("A", 5000, 5), "b": video("B")})
        self.assertIn("B — 2 abone / 1000 izlenme (2.00", rows[0])
        self.assertIn("A — 5 abone / 5000 izlenme (1.00", rows[1])

    def test_ineligible(self):
        for p in [video("A", age=23), video("B", 999), video("C", 0),
                  video("D", subs=0), dict(title="Old", age_h=72, views=50000, subs=42)]:
            self.assertEqual(subscriber_leaders({"a": p}), [])

    def test_limit_and_ties(self):
        rows = subscriber_leaders({i: video(str(i), i * 1000, i) for i in range(1, 5)})
        self.assertEqual(len(rows), 3)
        self.assertIn("4 abone", rows[0])

    def test_prompt_with_and_without_analytics(self):
        perf = {i: video(str(i)) for i in range(3)}
        self.assertIn("ABONE KAZANDIRANLAR", prompt_block({"perf": perf}))
        for p in perf.values():
            del p["analytics_views"]
        prompt = prompt_block({"perf": perf})
        self.assertNotIn("ABONE KAZANDIRANLAR", prompt)
        self.assertIn("EN İYİ GİDENLER", prompt)
