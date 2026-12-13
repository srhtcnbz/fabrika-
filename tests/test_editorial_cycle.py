import unittest
from collections import Counter
from unittest.mock import patch
from fabrika import main, ideas


class EditorialTests(unittest.TestCase):
    def test_cycle(self):
        tr, en = main.load_channels()[:2]
        self.assertFalse(tr["prune"]["enabled"])
        self.assertNotIn("editorial_cycle", en)
        mine = [{}]
        for _ in range(20):
            name, reason = main.editorial_target(tr, mine)
            self.assertIn(name, [s["name"] for s in tr["series"]])
            with patch.object(ideas, "TARGET", [(name, reason)]):
                self.assertIn("kesin olarak " + name, ideas._series_note(tr))
            mine.append({"editorial_target": name})
        counts = Counter(i.get("editorial_target") for i in mine)
        self.assertEqual(counts["Ya Böyle Olsaydı?"], 8)
        self.assertEqual(counts["Bilim Şokları"] + counts["Gündelik Bilim"], 5)
        self.assertEqual(counts["Uzayın Sırları"], 3)
        self.assertEqual(counts["Hayvanlar Alemi"] + counts["İnsan Vücudu"], 2)
        self.assertEqual(counts["Tarihin Gizemleri"], 2)
        self.assertEqual(main.editorial_target(tr, mine)[0], mine[1]["editorial_target"])
