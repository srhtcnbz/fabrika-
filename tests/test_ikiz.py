import datetime as dt
import json

import pytest
from fabrika import ikiz, main as M, video

BUGUN = dt.date(2026, 12, 23)


def _spec():
    return {"brand_id": "tema_belgesel", "muzik": "doga", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["Şimşeğin içi", "*kaç derece?*"], "say": "Şimşeğin içi kaç derece?", "prompt": "lightning storm over a dark city at night",
         "stock": "lightning night", "_stock_id": "111", "frames": ["a.jpg"], "bg_src": "a.jpg"},
        {"type": "illus", "dur": 5, "caption": ["30.000 °C"], "say": "Yaklaşık otuz bin derece.", "prompt": "a bright lightning bolt close up in a storm",
         "stock": "lightning bolt", "_stock_id": "pixabay:22", "frames": ["b.jpg"], "src": "b.jpg", "gecmis": True},
        {"type": "outro", "dur": 3, "text": "Güneş yüzeyinin *beş katı.*", "say": "Güneş yüzeyinin beş katı."}]}


def _item(i, day="2026-12-22", **k):
    return dict(dict(id=i, day=day, title=f"Video {i}", hashtags=[], claims=[], score=6, status="published", results={"youtube": "yt" + i}), **k)


def _ceviri():
    return {"title": "How hot is lightning inside?", "description": "Hotter than the Sun's surface.", "hashtags": ["#science"], "claims": ["c"],
            "scenes": [{"lines": ["How hot is it", "*inside lightning?*"], "say": "How hot is it inside lightning?"},
                       {"caption": ["30,000 °C"], "say": "About thirty thousand degrees.", "stock": "BAŞKA"},
                       {"text": "Five times the *Sun's surface.*", "say": "Five times the Sun's surface."}]}


def _kayit(meta=None, i="a"):
    meta = {} if meta is None else meta
    ikiz.sakla(meta, _item(i), ikiz.tarif({"caption": "Açıklama\n\nVideo: Ada / Pexels"}, _spec()))
    return meta["ikiz"][-1]


def test_tarif_pins_chosen_footage():
    k = _kayit()
    assert [s.get("stock") for s in k["scenes"]] == ["pexels:111", "pixabay:22", None]
    assert not any(x in s for s in k["scenes"] for x in ikiz.GECICI)
    assert k["caption"] == "Açıklama"


def test_sakla_skips_unfit_videos():
    t = ikiz.tarif({}, _spec())
    for bad in ({"low": True}, {"fallback": True}, {"haber": {"url": "x"}}, {"fragman": "f"}, {"series": "Gökyüzü Takvimi"}):
        assert not ikiz.sakla({}, _item("a", **bad), t)


def test_sec_prefers_watched_and_skips_used_rejected_old():
    meta = {}
    t = ikiz.tarif({}, _spec())
    q = [_item("cok"), _item("az"), _item("yeni", score=9), _item("red", status="rejected"), _item("eski", day="2026-11-01")]
    for it in q:
        ikiz.sakla(meta, it, t)
    meta["perf"] = {"ytcok": {"views": 1018, "age_h": 40}, "ytaz": {"views": 12, "age_h": 60}, "ytyeni": {"views": 5, "age_h": 3},
                    "ytred": {"views": 9999, "age_h": 60}, "yteski": {"views": 9999, "age_h": 900}}
    sira = []
    while (k := ikiz.sec(meta, q, BUGUN)):
        sira.append(k["id"])
        ikiz.kullanildi(meta, k["id"])
    assert sira == ["cok", "yeni", "az"]


def test_cevir_changes_only_text():
    k = _kayit()
    idea = ikiz.cevir(k, lambda p: json.dumps(_ceviri()))
    sc = idea["spec"]["scenes"]
    assert [s.get("stock") for s in sc] == ["pexels:111", "pixabay:22", None]          # çeviri çekimi değiştiremez
    assert sc[1]["say"].startswith("About") and sc[1]["gecmis"] and sc[1]["dur"] == 5
    assert idea["spec"]["lang"] == "en" and idea["ikiz"] == "a" and idea["score"] == 6


def test_cevir_retries_then_fails_and_can_skip():
    k, n = _kayit(), []
    bad = _ceviri(); bad["scenes"].pop()
    def ask(p):
        n.append(p)
        return json.dumps(bad if len(n) == 1 else _ceviri())
    assert ikiz.cevir(k, ask)["title"] and "rejected" in n[1]
    with pytest.raises(ValueError):
        ikiz.cevir(k, lambda p: json.dumps(bad))
    assert ikiz.cevir(k, lambda p: '{"skip": "Turkish idiom"}') is None


def test_ikiz_idea_falls_back(monkeypatch):
    from fabrika import ideas
    monkeypatch.setattr(M.storage, "save_meta", lambda m: None)
    en = next(c for c in M.load_channels() if c["id"] == "promptlab_en")
    tr = M.load_channels()[0]
    meta = {}
    _kayit(meta, "a"), _kayit(meta, "b")
    q = [_item("a"), _item("b")]
    assert en["ikiz"] and M._ikiz_idea(tr, meta, q, BUGUN) is None                      # ana kanal ikiz üretmez
    assert M._ikiz_idea(en, {}, q, BUGUN) is None                                       # depo boş: kendi videosu
    cevap = iter(['{"skip": "x"}', json.dumps(_ceviri())])
    monkeypatch.setattr(ideas, "_ask", lambda p: next(cevap))
    assert M._ikiz_idea(en, meta, q, BUGUN)["title"] == "How hot is lightning inside?"
    assert sum(k["used"] for k in meta["ikiz"]) == 1                                    # atlanan bir daha denenmez
    def dead(p): raise RuntimeError("kota")
    monkeypatch.setattr(ideas, "_ask", dead)
    assert M._ikiz_idea(en, meta, q, BUGUN) is None


def test_twin_render_skips_self_review(monkeypatch):
    from fabrika import ideas, render_scenes, tts
    idea = ikiz.cevir(_kayit(), lambda p: json.dumps(_ceviri()))
    monkeypatch.setattr(video, "_illus_step", lambda *a, **k: None)
    monkeypatch.setattr(video, "_photos_step", lambda *a, **k: None)
    monkeypatch.setattr(ideas, "critique", lambda *a, **k: pytest.fail("ikiz yeniden denetlenmemeli"))
    monkeypatch.setattr(render_scenes, "contact_sheet", lambda *a, **k: pytest.fail("ikiz yeniden denetlenmemeli"))
    monkeypatch.setattr(tts, "synth", lambda *a, **k: None)
    monkeypatch.setattr(render_scenes, "render_spec", lambda spec, out, audio: out)
    ch = {"video": {"voice": True, "music": False, "mascot": False, "quality_gate": "off"}}
    assert video.render(ch, idea).endswith("final.mp4")
