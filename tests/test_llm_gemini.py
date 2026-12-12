"""Claude başarısız olunca Gemini metin yedeği (11 Ara: OAuth token iptali -> görselsiz yedek şablon ve ilgisiz stok çekim)."""
import json, subprocess
from types import SimpleNamespace

from fabrika import claude_creds, ideas, llm_gemini, photos

import pytest


@pytest.fixture(autouse=True)
def no_store(monkeypatch):
    monkeypatch.setattr(claude_creds, "_DONE", [True])   # depo okuması (gh) subprocess sayımını bozmasın


class Resp:
    def __init__(self, status, js=None, text=""):
        self.status_code, self._js, self.text = status, js or {}, text or json.dumps(js or {})

    def json(self):
        return self._js


def ok(text):
    return Resp(200, {"candidates": [{"content": {"parts": [{"text": "düşünce", "thought": True}, {"text": text}]}}]})


def test_body_inline_image_and_web(tmp_path):
    img = tmp_path / "sheet.jpg"
    img.write_bytes(b"\xff\xd8\xff" + b"0" * 50)
    b = llm_gemini.body("seç", image=str(img), web=True)
    parts = b["contents"][0]["parts"]
    assert parts[0]["inline_data"]["mime_type"] == "image/jpeg" and parts[0]["inline_data"]["data"]
    assert "ekli" in parts[1]["text"] and parts[1]["text"].endswith("seç")
    assert b["tools"] == [{"google_search": {}}]
    assert "tools" not in llm_gemini.body("x")


def test_text_skips_thoughts_and_rejects_empty():
    assert llm_gemini.text_of(ok("{\"a\":1}").json()) == "{\"a\":1}"
    for js in ({"candidates": []}, {"candidates": [{"content": {"parts": [{"text": " "}]}, "finishReason": "MAX_TOKENS"}]}):
        try:
            llm_gemini.text_of(js)
            assert False
        except ValueError:
            pass


def test_ask_model_chain_and_transient_retry(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("FABRIKA_GEMINI_TEXT_MODEL", raising=False)
    calls = []

    def post(url, **kw):
        calls.append(url.split("/models/")[1].split(":")[0])
        return Resp(429, text="quota") if len(calls) <= 2 else ok("tamam")

    assert llm_gemini.ask("p", post=post, sleep=lambda s: None) == "tamam"
    assert calls == ["gemini-flash-latest", "gemini-pro-latest", "gemini-flash-lite-latest"]
    assert calls[:2] == ["gemini-flash-latest", "gemini-pro-latest"]


def test_ask_permanent_error_raises(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    try:
        llm_gemini.ask("p", post=lambda url, **kw: Resp(400, text="bad"), sleep=lambda s: None)
        assert False
    except RuntimeError as e:
        assert "HTTP 400" in str(e)


def test_models_env_first():
    assert llm_gemini.models("x, gemini-pro-latest") == ["x", "gemini-pro-latest", "gemini-flash-latest", "gemini-flash-lite-latest"]


def test_claude_auth_failure_falls_back_once(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "t")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("FABRIKA_LLM_GEMINI", raising=False)
    monkeypatch.setattr(ideas, "CLAUDE_DEAD", [False])
    runs, asked = [], []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: runs.append(1) or SimpleNamespace(
        returncode=1, stdout="Failed to authenticate: OAuth token revoked.", stderr=""))
    monkeypatch.setattr(llm_gemini, "ask", lambda p, image=None, web=False: asked.append((p, image, web)) or "{}")
    assert ideas._ask("a") == "{}"
    assert ideas._ask("b", image="/x.jpg") == "{}"
    assert len(runs) == 1 and ideas.CLAUDE_DEAD[0]                 # ikinci çağrı Claude'u hiç denemez
    assert asked == [("a", None, False), ("b", "/x.jpg", False)]


def test_no_fallback_when_disabled(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "t")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("FABRIKA_LLM_GEMINI", "0")
    monkeypatch.setattr(ideas, "CLAUDE_DEAD", [False])
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout="Failed to authenticate", stderr=""))
    try:
        ideas._ask("a")
        assert False
    except RuntimeError as e:
        assert "claude CLI" in str(e)


def test_claude_ok_does_not_call_gemini(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "t")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ideas, "CLAUDE_DEAD", [False])
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="OK", stderr=""))
    monkeypatch.setattr(llm_gemini, "ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("çağrılmamalı")))
    assert ideas._ask("a") == "OK"


def test_world_word_no_longer_adds_earth_photo():
    for t in ("Kazan: Dünyanın en kuzeydeki camisi", "Dünyanın en soğuk çölü", "Earthquake nasıl ölçülür"):
        assert photos.suggest_search(t) != "Blue Marble Earth Apollo 17", t
    assert photos.suggest_search("Dünya gezegeni uzaydan nasıl görünür") == "Blue Marble Earth Apollo 17"
