"""Claude tur sınırı: 23 Ara'da 7 üretimin 3'ünde `claude -p --max-turns 1` "Reached max turns" verdi ve istek
gemini-flash-lite'a düştü (senaryo, öz denetim). Tur sınırında Claude daha fazla turla bir kez daha denenir."""
import subprocess
from types import SimpleNamespace

from fabrika import claude_creds, ideas, llm_gemini


def _setup(monkeypatch, results):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "t")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("FABRIKA_LLM_GEMINI", raising=False)
    monkeypatch.delenv("FABRIKA_MODEL", raising=False)
    monkeypatch.setattr(ideas, "CLAUDE_DEAD", [False])
    monkeypatch.setattr(claude_creds, "apply_env", lambda: None)   # depo okuması da subprocess.run kullanıyor
    cmds = []

    def run(cmd, **kw):
        cmds.append(cmd)
        return results[len(cmds) - 1]
    monkeypatch.setattr(subprocess, "run", run)
    return cmds


def _turns(cmd):
    return cmd[cmd.index("--max-turns") + 1]


LIMIT = SimpleNamespace(returncode=1, stdout="Error: Reached max turns (1)", stderr="")
OK = SimpleNamespace(returncode=0, stdout='{"title": "x"}', stderr="")


def test_turns():
    assert [ideas._turns(), ideas._turns(image="a.jpg"), ideas._turns(web=True)] == [1, 4, 20]
    assert [ideas._turns(retry=True), ideas._turns(image="a.jpg", retry=True), ideas._turns(web=True, retry=True)] == [3, 12, 60]


def test_turn_limit_retries_claude_not_gemini(monkeypatch, capsys):
    cmds = _setup(monkeypatch, [LIMIT, OK])
    monkeypatch.setattr(llm_gemini, "ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Gemini çağrılmamalı")))
    assert ideas._ask("senaryo yaz") == '{"title": "x"}'
    assert [_turns(c) for c in cmds] == ["1", "3"]
    assert "tur sınırına takıldı" in capsys.readouterr().out
    assert not ideas.CLAUDE_DEAD[0]


def test_turn_limit_with_image_keeps_read_tool(monkeypatch):
    cmds = _setup(monkeypatch, [SimpleNamespace(returncode=1, stdout="Error: Reached max turns (4)", stderr=""), OK])
    assert ideas._ask("puanla", image="/tmp/k.jpg") == '{"title": "x"}'
    assert [_turns(c) for c in cmds] == ["4", "12"]
    assert all(c[c.index("--allowedTools") + 1] == "Read" for c in cmds)


def test_turn_limit_twice_falls_back_to_gemini(monkeypatch):
    cmds = _setup(monkeypatch, [LIMIT, LIMIT])
    monkeypatch.setattr(llm_gemini, "ask", lambda p, image=None, web=False: "gemini")
    assert ideas._ask("senaryo yaz") == "gemini"
    assert len(cmds) == 2                                           # yalnız bir yeniden deneme
    assert not ideas.CLAUDE_DEAD[0]                                 # oturum hatası değil: sonraki çağrı yine Claude


def test_other_error_is_not_retried(monkeypatch):
    cmds = _setup(monkeypatch, [SimpleNamespace(returncode=1, stdout="", stderr="API Error: 529 overloaded")])
    monkeypatch.setattr(llm_gemini, "ask", lambda p, image=None, web=False: "gemini")
    assert ideas._ask("a") == "gemini"
    assert len(cmds) == 1


def test_duz_istek_aracsiz(monkeypatch):
    cmds = _setup(monkeypatch, [OK, OK, OK])
    ideas._ask("senaryo yaz"); ideas._ask("puanla", image="/tmp/k.jpg"); ideas._ask("doğrula", web=True)
    assert [c[c.index("--tools") + 1] if "--tools" in c else None for c in cmds] == ["", "Read", None]


def test_ingilizce_konu_tekrari():
    h = ["What if all of Earth's ice melted?"]
    assert not ideas._duplicate_of("What if Earth lost its atmosphere for just five seconds?", h)
    assert ideas._duplicate_of("What if the magnetic field vanished?", ["What if Earth lost its magnetic field?"])
