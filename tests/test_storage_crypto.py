import json, os
os.environ.setdefault("GITHUB_REPOSITORY", "o/r")
from fabrika import storage


def test_seal_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_KEY", "test-anahtar-123")
    p = tmp_path / "meta.json"
    p.write_text(json.dumps({"not": "gizli", "tg_chat": 42}), encoding="utf-8")
    storage._seal(str(p))
    raw = p.read_bytes()
    assert raw.startswith(storage.MAGIC) and b"gizli" not in raw
    storage._open_file(str(p))
    assert json.loads(p.read_text(encoding="utf-8"))["tg_chat"] == 42


def test_plaintext_still_readable(tmp_path, monkeypatch):
    monkeypatch.delenv("STATE_KEY", raising=False)
    p = tmp_path / "q.json"
    p.write_text("[]", encoding="utf-8")
    assert open(storage._open_file(str(p))).read() == "[]"


def test_encrypted_without_key_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_KEY", "k1-uzun-anahtar")
    p = tmp_path / "q.json"
    p.write_text("[1]", encoding="utf-8")
    storage._seal(str(p))
    monkeypatch.delenv("STATE_KEY")
    try:
        storage._open_file(str(p))
        assert False, "anahtarsız şifreli dosya boş durum gibi okunmamalı"
    except storage.NoKey:
        pass


def test_event_update(tmp_path, monkeypatch):
    from fabrika import notify
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps({"inputs": {"telegram_update": "{\"update_id\": 5}"}}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    assert notify._event_update() == "{\"update_id\": 5}"


def test_expire_pending(monkeypatch):
    main = __import__("pytest").importorskip("fabrika.main")
    gone = []
    monkeypatch.setattr(main.storage, "delete_file", gone.append)
    monkeypatch.setattr(main.storage, "save_queue", lambda q: None)
    q = [{"id": "a", "status": "pending", "day": "2026-10-30", "video_key": "videos/x/1.mp4"},
         {"id": "b", "status": "pending", "day": "2099-01-01", "video_key": "videos/x/2.mp4"},
         {"id": "c", "status": "approved", "day": "2026-10-30", "video_key": "videos/x/3.mp4"},
         {"id": "d", "status": "pending", "day": "2026-11-21-elle", "video_key": "videos/x/4.mp4"}]
    assert main._expire_pending(q) == 2 and gone == ["videos/x/1.mp4", "videos/x/4.mp4"]
    assert q[1]["status"] == "pending" and q[2]["status"] == "approved"


def test_quiet_mode_buffers_auto_video(monkeypatch, tmp_path):
    from fabrika import notify
    meta = {}
    monkeypatch.setattr(storage, "load_meta", lambda: dict(meta))
    monkeypatch.setattr(storage, "save_meta", lambda m: meta.update(m))
    monkeypatch.setattr(notify, "QUIET", True)
    sent = []
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: sent.append(a))
    item = {"id": "x", "channel": "c", "title": "Everest", "caption": "", "hashtags": [], "score": 7, "ses_farki_db": 14.0}
    notify.send_for_review(item, str(tmp_path / "yok.mp4"), auto=True)
    assert not sent and "Everest" in meta["digest"][0] and "14.0 dB" in meta["digest"][0]
    assert notify.take_digest(meta) and "digest" not in meta


def test_prune_hides_only_old_weak_public(monkeypatch):
    an = __import__("pytest").importorskip("fabrika.analytics")
    meta = {}
    monkeypatch.setattr(an.storage, "load_meta", lambda: dict(meta))
    monkeypatch.setattr(an.storage, "save_meta", lambda m: meta.update(m))
    monkeypatch.setattr(an.notify, "info", lambda t: None)
    calls = []
    class Req:
        def __init__(self, b): self.b = b
        def execute(self): calls.append(self.b["id"]); return {}
    class Vids:
        def update(self, part, body): return Req(body)
    class YT:
        def videos(self): return Vids()
    def v(i, days, views, status="public"):
        import datetime as dt
        pub = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat().replace("+00:00", "Z")
        return {"id": i, "snippet": {"publishedAt": pub, "title": i}, "statistics": {"viewCount": str(views)}, "status": {"privacyStatus": status}}
    items = [v("eski_zayif", 10, 40), v("yeni_zayif", 2, 5), v("eski_iyi", 10, 1200), v("zaten_gizli", 10, 3, "private")]
    assert an.prune(YT(), items, cfg={"days": 7, "min_views": 300, "max_per_run": 3}) == ["eski_zayif"]
    assert calls == ["eski_zayif"] and meta["gizlenen"][0]["views"] == 40
