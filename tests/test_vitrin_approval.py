"""Yayın kuyruğunda vitrin onayını koruyan regresyon testi."""
import unittest
from unittest.mock import patch

from fabrika import main


class PublishApprovalTest(unittest.TestCase):
    def test_pending_vitrin_requires_manual_approval(self):
        channel = dict(id="demo", auto_publish=True, min_score=5, platforms={})
        for vitrin, score, status, expected in [
            (True, 5, "pending", "pending"),
            (True, 8, "pending", "pending"),  # teknik kontrolden geçmedi
            (True, 8, "approved", "approved"),
            (False, 5, "pending", "approved"),
            (False, 4, "pending", "pending"),
            (True, 9, "rejected", "rejected"),
        ]:
            with self.subTest(vitrin=vitrin, score=score, status=status):
                item = dict(channel="demo", id="clip", title="Demo", vitrin=vitrin,
                            score=score, status=status, fallback=False)
                with patch.object(main, "storage") as storage, \
                        patch.object(main, "load_channels", return_value=[channel]), \
                        patch.object(main, "slot_open", return_value=False) as slot:
                    storage.load_queue.return_value = [item]
                    main.publish()
                    self.assertEqual(item["status"], expected)
                    self.assertEqual(slot.called, expected == "approved")
