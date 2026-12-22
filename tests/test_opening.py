import unittest
from unittest.mock import patch
from fabrika import belgesel


class OpeningTest(unittest.TestCase):
    def test_short_question_and_retry(self):
        scenes = [dict(type="hook", say="Ahtapotun üç kalbi neden var?", dur=4, prompt="octopus")]
        for i in range(4):
            scenes.append(dict(type="outro" if i == 3 else "illus", dur=6, prompt="ocean", stock="octopus underwater",
                               say=f"Bu sahnede {i} numaralı örneği yakından ve dikkatle tekrar inceleyelim."))
        self.assertIsNone(belgesel.issue(scenes))
        scenes[0]["say"] = "Bir ahtapotun neden tam üç kalbi var?"
        self.assertIn("4-6", belgesel.issue(scenes))
        self.assertIsNone(belgesel.issue(scenes, strict=False))

    @patch.object(belgesel, "enabled", return_value=True)
    def test_timing(self, enabled):
        hook = dict(type="hook")
        spec = dict(voice_style="belgesel", scenes=[hook])
        for words in (None, [], [[0, None]], [[0, -1]]):
            hook["words"] = words
            self.assertEqual(belgesel.opening_note(spec), "")
        hook["words"] = [[0, 1, "A"], [2, 3, "B"]]
        self.assertIn("içinde", belgesel.opening_note(spec))
        hook["words"][-1][1] = 3.2
        self.assertIn("aşıldı", belgesel.opening_note(spec))
        spec["lang"] = "en"
        self.assertEqual(belgesel.opening_note(spec), "")
