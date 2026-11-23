"""Çalıştır: python -m unittest discover -s tests   (ağ yok; requests taklit edilir)"""
import json, os, sys, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("GITHUB_REPOSITORY", "srhtcnbz/fabrika-")

from fabrika import notify  # noqa: E402

UPD = {"update_id": 5, "message": {"chat": {"id": 42, "type": "private"}, "text": "/uret@fabrika_bot"}}
OTHER = {"update_id": 6, "message": {"chat": {"id": 99, "type": "private"}, "text": "/uret"}}


class Poll(unittest.TestCase):
    def setUp(self):
        for k in ("TELEGRAM_UPDATE", "FABRIKA_TELEGRAM_WEBHOOK"):
            os.environ.pop(k, None)

    def run_poll(self, env, get=None):
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(notify, "_chat", "42"), \
                mock.patch.object(notify, "requests") as rq:
            if get is not None:
                rq.get.return_value.json.return_value = get
            res = notify.poll()
        return res, rq

    def test_env_update_command(self):
        (out, cmds, texts), rq = self.run_poll({"TELEGRAM_UPDATE": json.dumps(UPD)})
        self.assertEqual(cmds, ["uret"])
        rq.get.assert_not_called()
        rq.post.assert_not_called()                # deleteWebhook/offset yok

    def test_env_update_result_wrapper_and_other_chat(self):
        (_, cmds, _), _ = self.run_poll({"TELEGRAM_UPDATE": json.dumps({"result": [UPD, OTHER]})})
        self.assertEqual(cmds, ["uret"])           # yabancı sohbet yok sayılır

    def test_env_update_callback_and_bad_json(self):
        cb = {"update_id": 7, "callback_query": {"id": "1", "data": "ok:abc"}}
        (out, _, _), rq = self.run_poll({"TELEGRAM_UPDATE": json.dumps(cb)})
        self.assertEqual(out, [("abc", "ok")])
        rq.post.assert_called_once()               # yalnızca answerCallbackQuery
        res, _ = self.run_poll({"TELEGRAM_UPDATE": "{bozuk"})
        self.assertEqual(res, ([], [], []))

    def test_webhook_mode_skips_telegram(self):
        for v in ("1", "true", "YES"):
            res, rq = self.run_poll({"FABRIKA_TELEGRAM_WEBHOOK": v})
            self.assertEqual(res, ([], [], []))
            rq.get.assert_not_called()
            rq.post.assert_not_called()

    def test_webhook_mode_with_update_never_deletes_webhook(self):
        _, rq = self.run_poll({"FABRIKA_TELEGRAM_WEBHOOK": "true", "TELEGRAM_UPDATE": json.dumps(UPD)})
        self.assertFalse([c for c in rq.post.call_args_list if "deleteWebhook" in str(c)])
        rq.get.assert_not_called()

    def test_getupdates_path_when_webhook_off(self):
        (_, cmds, _), rq = self.run_poll({"FABRIKA_TELEGRAM_WEBHOOK": "false"}, get={"ok": True, "result": [UPD]})
        self.assertEqual(cmds, ["uret"])
        urls = [str(c) for c in rq.get.call_args_list]
        self.assertTrue(any("getUpdates" in u for u in urls))
        self.assertTrue(any("offset" in u for u in urls))   # ack: offset=6

    def test_409_deletes_webhook_only_when_off(self):
        with mock.patch.object(notify, "_chat", "42"), mock.patch.object(notify, "requests") as rq:
            rq.get.return_value.json.side_effect = [{"ok": False, "error_code": 409}, {"ok": True, "result": []}]
            notify.poll()
        self.assertTrue(any("deleteWebhook" in str(c) for c in rq.post.call_args_list))


class Info(unittest.TestCase):
    def test_info_reports_failure(self):
        with mock.patch.object(notify, "TOKEN", "t"), mock.patch.object(notify, "_chat", "42"), mock.patch.object(notify, "requests") as rq:
            rq.RequestException = Exception
            rq.post.return_value.status_code = 403
            self.assertFalse(notify.info("x"))
            rq.post.return_value.status_code = 200
            self.assertTrue(notify.info("x"))


if __name__ == "__main__":
    unittest.main()
