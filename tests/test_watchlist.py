import datetime as dt
import unittest
from unittest.mock import MagicMock, patch
from fabrika import outliers as o


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime.now(dt.timezone.utc)
        self.yt = MagicMock()
        self.yt.channels().list().execute.return_value = {
            "items": [{"contentDetails": {"relatedPlaylists": {"uploads": "p"}}}]}
        self.yt.playlistItems().list().execute.return_value = {
            "items": [{"contentDetails": {"videoId": str(i)}} for i in range(6)]}
        self.rows = [dict(id=str(i), contentDetails={"duration": "PT30S"},
                          snippet={"title": "Example", "publishedAt": (self.now-dt.timedelta(days=3)).isoformat()},
                          statistics={"viewCount": str(500 if i == 0 else 100)}) for i in range(6)]
        self.yt.videos().list().execute.return_value = {"items": self.rows}

    def hits(self):
        return o.channel_hits(self.yt, "example", self.now)

    def test_threshold_and_duplicate(self):
        self.rows.append(self.rows[0])
        self.assertEqual([v["ratio"] for v in self.hits()], [5])
        self.rows[0]["statistics"]["viewCount"] = "499"
        self.assertFalse(self.hits())

    def test_age_groups(self):
        for age in (0, 7, 30, 90):
            self.rows[-1]["snippet"]["publishedAt"] = (self.now-dt.timedelta(days=age)).isoformat()
            self.assertFalse(self.hits())
        for age in (7, 30, 89):
            for row in self.rows:
                row["snippet"]["publishedAt"] = (self.now-dt.timedelta(days=age)).isoformat()
            self.assertEqual(len(self.hits()), 1)

    def test_duration_and_missing_data(self):
        for duration in ("PT3M1S", "PT0S", ""):
            self.rows[-1]["contentDetails"]["duration"] = duration
            self.assertFalse(self.hits())

    def test_page_and_isolation(self):
        data = self.yt.playlistItems().list().execute.return_value
        self.yt.playlistItems().list().execute.side_effect = [dict(data, nextPageToken="more"), data]
        self.assertEqual(len(self.hits()), 1)
        with patch.object(o, "WATCH", ("a", "b")), patch.object(o, "channel_hits", side_effect=[ValueError(), []]):
            self.assertEqual(o.watchlist(self.yt, self.now), ([], ["b"]))

    def test_report_and_prompt_without_search_results(self):
        notify = MagicMock()
        with patch.object(o, "storage") as storage, patch.object(o, "scan", return_value={}), patch.object(o, "WATCH", ("example",)):
            storage.load_meta.return_value = {}
            first = o.run(self.yt, notify_fn=notify)
            self.assertIn("youtu.be/0", notify.call_args.args[0])
            for lang in ("tr", "en"):
                self.assertIn("Example", o.note({"outliers": first}, lang))
            o.run(self.yt, notify_fn=notify, force=True)
            notify.assert_called_once()
