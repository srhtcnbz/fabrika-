"""12 Ara: Claude anahtarı telefondan yenilenince şifreli depoya yazılır; radar Claude düşerse Gemini'ye geçer. Ağ yok."""
import os
import subprocess

os.environ.setdefault("GITHUB_REPOSITORY", "test/fabrika")
from types import SimpleNamespace

from fabrika import claude_creds, llm_gemini, notify, radar, storage


def test_stored_token_wins(monkeypatch):
    monkeypatch.setattr(claude_creds, "_DONE", [False])
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "eski")
    monkeypatch.setattr(storage, "load_meta", lambda: {"claude_token": {"token": "yeni", "date": "2026-12-12"}})
    assert claude_creds.apply_env() == "depo"
    import os
    assert os.environ["CLAUDE_CODE_OAUTH_TOKEN"] == "yeni"


def test_secret_used_when_store_empty(monkeypatch):
    monkeypatch.setattr(claude_creds, "_DONE", [False])
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "eski")
    monkeypatch.setattr(storage, "load_meta", lambda: {})
    assert claude_creds.apply_env() == "secret"


def test_save_needs_key(monkeypatch):
    saved = {}
    monkeypatch.setattr(storage, "_key", lambda: "")
    assert claude_creds.save("t") is False
    monkeypatch.setattr(storage, "_key", lambda: "k")
    monkeypatch.setattr(storage, "load_meta", lambda: {"x": 1})
    monkeypatch.setattr(storage, "save_meta", lambda m: saved.update(m))
    assert claude_creds.save("t") and saved["claude_token"]["token"] == "t" and saved["x"] == 1


def _radar_env(monkeypatch, sent, meta):
    monkeypatch.setattr(claude_creds, "_DONE", [True])
    monkeypatch.setattr(storage, "load_meta", lambda: dict(meta))
    monkeypatch.setattr(storage, "save_meta", lambda m: meta.update(m))
    monkeypatch.setattr(notify, "info", lambda t: sent.append(t))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="Failed to authenticate: OAuth token revoked"))


def test_radar_falls_back_to_gemini(monkeypatch):
    sent, meta = [], {}
    _radar_env(monkeypatch, sent, meta)
    monkeypatch.setattr(llm_gemini, "available", lambda: True)
    report = "• Ne: yeni model | Fayda: daha iyi görsel | Zorluk: kolay | Kaynak: https://example.org\n" * 4 + "ÖNERİM: dene"
    monkeypatch.setattr(llm_gemini, "ask", lambda p, image=None, web=False: report if web else "")
    radar.run()
    assert sent and sent[0].startswith("🛰") and meta["radar"]["text"].startswith("• Ne")


def test_radar_reports_when_no_fallback(monkeypatch):
    sent, meta = [], {}
    _radar_env(monkeypatch, sent, meta)
    monkeypatch.setattr(llm_gemini, "available", lambda: False)
    radar.run()
    assert len(sent) == 1 and "çalışmadı" in sent[0] and "revoked" in sent[0]
