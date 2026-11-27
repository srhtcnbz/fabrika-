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
