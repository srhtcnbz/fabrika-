import os
os.environ.setdefault("TG_TOKEN", "x"); os.environ.setdefault("TG_CHAT_ID", "1")
from fabrika import yt_auth, yt_creds


def test_code_from_pasted_url():
    assert yt_auth.code_from("http://127.0.0.1:8765/?code=4/0AbC-d_E&scope=https://www.googleapis.com/auth/youtube") == "4/0AbC-d_E"
    assert yt_auth.code_from("127.0.0.1:8765/?state=1&code=4%2F0Xy_z&scope=a") == "4/0Xy_z"
    assert yt_auth.code_from("4/0AbCdEf") == "4/0AbCdEf"
    assert yt_auth.code_from("videolar daha hızlı olsun") is None
    assert yt_auth.code_from("http://127.0.0.1:8765/?error=access_denied") is None


def test_link_url_has_offline_consent():
    u = yt_auth.link_url("cid")
    assert "access_type=offline" in u and "prompt=consent" in u and "127.0.0.1" in u and "yt-analytics" in u


def test_token_prefers_store(monkeypatch):
    from fabrika import storage
    yt_creds._CACHE.clear()
    monkeypatch.setenv("YT_REFRESH_DEMIRYOLU_YT", "eski")
    monkeypatch.setattr(storage, "load_meta", lambda: {"yt_refresh": {"demiryolu_yt": "yeni"}})
    assert yt_creds.token("demiryolu_yt") == "yeni"
    yt_creds._CACHE.clear()
    monkeypatch.setattr(storage, "load_meta", lambda: {})
    assert yt_creds.token("demiryolu_yt") == "eski"
    yt_creds._CACHE.clear()


def test_wait_code_picks_fresh_message(monkeypatch):
    from fabrika import notify, storage
    monkeypatch.setattr(notify, "webhook_mode", lambda: False)
    monkeypatch.setattr(notify, "chat", lambda: "1")
    saved = {}
    monkeypatch.setattr(storage, "load_meta", lambda: {})
    monkeypatch.setattr(storage, "save_meta", lambda m: saved.update(m))
    ups = {"result": [
        {"message": {"chat": {"id": 1}, "date": 50, "text": "http://127.0.0.1:8765/?code=4/OLD&scope=x"}},      # bağlantıdan önce: eski
        {"message": {"chat": {"id": 9}, "date": 200, "text": "http://127.0.0.1:8765/?code=4/OTHER"}},          # başka sohbet
        {"message": {"chat": {"id": 1}, "date": 200, "text": "merhaba"}},
        {"message": {"chat": {"id": 1}, "date": 210, "text": "http://127.0.0.1:8765/?iss=x&code=4/0NEWCODE_abcdefghijklmnop&scope=y"}}]}

    class R:
        def json(self):
            return ups
    monkeypatch.setattr(yt_auth.requests, "get", lambda *a, **k: R())
    assert yt_auth.wait_code(100, minutes=0.05, sleep=0) == "4/0NEWCODE_abcdefghijklmnop"
    assert saved["yt_code_used"] == "abcdefghijklmnop"


def test_wait_code_skips_in_webhook_mode(monkeypatch):
    from fabrika import notify
    monkeypatch.setattr(notify, "webhook_mode", lambda: True)
    assert yt_auth.wait_code(0, minutes=0.01, sleep=0) is None
