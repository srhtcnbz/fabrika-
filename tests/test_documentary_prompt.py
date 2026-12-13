import unittest
from unittest.mock import patch
from fabrika import ideas, outliers


class DocumentaryPromptTest(unittest.TestCase):
    def prompt(self, rival):
        with patch.multiple(ideas, CINEMA=[True], HABER=[None], FRAGMAN=[None],
                            OUTLIER=[rival], PERF=["OWN_STATS"], LAST_FORMAT=[None]), \
                patch.object(ideas, "_theme_note", return_value=""), \
                patch.object(ideas.belgesel, "enabled", return_value=True):
            return ideas._blueprint_prompt({"language": "tr", "video": {}}, [])

    def test_real_watchlist_format_reaches_documentary(self):
        hit = dict(title="Example topic", handle="example", ratio=6, views=10000, days=2, sec=40)
        prompt = self.prompt(outliers.note({"outliers": {"channel_hits": [hit]}}))
        self.assertEqual(prompt.count("Example topic"), 1)
        self.assertIn("OWN_STATS", prompt)
        self.assertIn(ideas.belgesel.STORY, prompt)

    def test_no_competitor_data(self):
        prompt = self.prompt("")
        self.assertNotIn("Rakip verisi sonu", prompt)
        self.assertIn("Yeni plana geçişi", prompt)
        self.assertIn("OWN_STATS", prompt)
