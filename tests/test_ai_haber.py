import datetime as dt
from fabrika import ai_haber

T = dt.date(2026, 12, 7)
OK = {"sirket": "x", "baslik": "Yeni model", "tarih": "2026-12-06", "url": "https://openai.com/news/yeni-model",
      "olgular": ["Model bugünden itibaren herkese açık.", "Önceki sürümden iki kat hızlı çalışıyor.", "Ücretsiz planda günlük sınır var."]}


def test_only_official_domains():
    assert ai_haber.official("https://www.anthropic.com/news/x") == "Anthropic"
    assert ai_haber.official("https://deepmind.google/discover/blog/x") == "Google"
    assert ai_haber.official("https://techcrunch.com/2026/12/06/openai") is None
    assert ai_haber.official("https://openai.com.evil.example/news") is None
    assert ai_haber.official("https://notopenai.com/news") is None


def test_valid_rules():
    assert ai_haber.valid(OK, T)
    assert not ai_haber.valid(dict(OK, url="https://www.theverge.com/x"), T)                 # resmî değil
    assert not ai_haber.valid(dict(OK, tarih="2026-11-20"), T)                               # eski
    assert not ai_haber.valid(dict(OK, tarih="2026-12-09"), T)                               # gelecekte
    assert not ai_haber.valid(dict(OK, olgular=["tek olgu yeterli değil burada"]), T)        # az olgu
    assert not ai_haber.valid(OK, T, used=[OK["url"]])                                       # daha önce işlendi
    assert not ai_haber.valid({"yok": True}, T)


def test_find_caches_and_rejects_unofficial():
    calls = []

    def ask(prompt, web=False):
        calls.append(web)
        return 'işte: {"sirket":"OpenAI","baslik":"Yeni model","tarih":"2026-12-06","url":"https://example-news.com/openai","olgular":["a'+'a'*20+'","b'+'b'*20+'","c'+'c'*20+'"]}'
    meta = {}
    assert ai_haber.find(meta, ask, T) is None and calls == [True]
    assert ai_haber.find(meta, ask, T) is None and len(calls) == 1                          # aynı gün yeniden sorulmaz
    import json
    meta2 = {}
    got = ai_haber.find(meta2, lambda p, web=False: json.dumps(OK), T)
    assert got["site"] == "OpenAI" and got["sirket"] == "x" and meta2["ai_haber"]["item"]["url"] == OK["url"]   # site alan adından, geliştiren modelden
    hf = dict(OK, sirket="Alibaba", url="https://huggingface.co/blog/qwen4")
    got = ai_haber.find({}, lambda p, web=False: json.dumps(hf), T)
    assert got["site"] == "Hugging Face" and got["sirket"] == "Alibaba" and "Alibaba" in ai_haber.note(got)


def test_due_once_per_day_after_first_video():
    ch = {"id": "k", "ai_haber": {"enabled": True, "after": 1, "until": "2026-12-14"}}
    d = "2026-12-07"
    assert not ai_haber.due(ch, [], {}, d)                                                   # günün ilk videosu normal
    q = [dict(channel="k", day=d, series="Hayvanlar Alemi")]
    assert ai_haber.due(ch, q, {}, d)
    assert not ai_haber.due(ch, q + [dict(channel="k", day=d, series=ai_haber.SERIES)], {}, d)
    assert not ai_haber.due(ch, q, {}, "2026-12-15")                                         # deneme bitti
    assert not ai_haber.due({"id": "k"}, q, {}, d)


def test_finish_adds_source_and_strips_brands():
    idea = {"caption": "Kısa açıklama", "spec": {"scenes": [{"type": "illus", "prompt": "the ChatGPT logo on a phone, OpenAI office"},
                                                             {"type": "illus", "prompt": "a glowing neural network"}]}}
    out = ai_haber.finish(idea, dict(OK, sirket="OpenAI"))
    assert out["series"] == ai_haber.SERIES and OK["url"] in out["caption"]
    p = out["spec"]["scenes"][0]["prompt"].lower()
    assert "chatgpt" not in p and "openai" not in p
    assert out["spec"]["scenes"][1]["prompt"] == "a glowing neural network"
    assert ai_haber.finish(out, dict(OK, sirket="OpenAI"))["caption"].count(OK["url"]) == 1


def test_note_forbids_speculation_and_logos():
    n = ai_haber.note(dict(OK, sirket="OpenAI"))
    assert "UYDURMA" in n and "LOGO" in n and OK["url"] in n
    assert ai_haber.note(None) == ""
