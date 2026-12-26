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


TR, EN = "demiryolu_tr", "promptlab_en"


def _item(i, day="2026-12-22", **k):
    return dict(dict(id=i, channel=TR, day=day, title=f"Video {i}", hashtags=[], claims=[], score=6, status="published", results={"youtube": "yt" + i}), **k)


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
    for bad in ({"low": True}, {"fallback": True}, {"haber": {"url": "x"}}, {"fragman": "f"}, {"series": "Gökyüzü Takvimi"}, {"ikiz": "x"}):
        assert not ikiz.sakla({}, _item("a", **bad), t)


def _depo(perf_tr, perf_en=None, **items):
    """perf: {video: (izlenme, yaş)}"""
    meta, q, t = {}, [], ikiz.tarif({}, _spec())
    for i, ch in [(i, TR) for i in perf_tr] + [(i, EN) for i in perf_en or {}]:
        q.append(_item(i, **{"channel": ch, **items.get(i, {})}))
        ikiz.sakla(meta, q[-1], t)
    meta["perf"] = {"yt" + i: {"views": v, "age_h": a} for i, (v, a) in perf_tr.items()}
    meta["perf_other"] = {EN: {"perf": {"yt" + i: {"views": v, "age_h": a} for i, (v, a) in (perf_en or {}).items()}}}
    return meta, q


def test_sec_takes_only_what_beats_the_target_channel():
    meta, q = _depo({"t1": (1018, 40), "t2": (400, 60), "t3": (120, 60), "t4": (9000, 5), "t5": (9999, 60)},
                    {"e1": (761, 30), "e2": (293, 60), "e3": (57, 70)}, t5={"day": "2026-11-01"})
    assert ikiz.esik(meta, EN, TR) == 175 and ikiz.esik(meta, TR, TR) == 400
    sira = []
    while (k := ikiz.sec(meta, q, BUGUN, TR, EN, TR)):
        sira.append(k["id"])
        ikiz.kullanildi(meta, k["id"])
    assert sira == ["t1", "t2"]                    # t3 eşik altı, t4 ölçülmemiş, t5 eski
    assert ikiz.sec(meta, q, BUGUN, EN, TR, TR)["id"] == "e1"      # ters yön: İngilizcede iyi giden Türkçeye
    ikiz.kullanildi(meta, "e1")
    assert ikiz.sec(meta, q, BUGUN, EN, TR, TR) is None


def test_half_and_half():
    assert [ikiz.sirasi(n) for n in range(4)] == [False, True, False, True]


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


def test_translate_to_turkish_uses_turkish_story_mode():
    from fabrika import belgesel
    p = []
    idea = ikiz.cevir(_kayit(), lambda x: p.append(x) or json.dumps(_ceviri()), "tr")
    assert "Turkish" in p[0] and "American English" not in p[0]
    assert idea["spec"]["lang"] == "tr" and belgesel.active(idea["spec"])


def test_ikiz_idea_falls_back(monkeypatch):
    from fabrika import ideas
    monkeypatch.setattr(M.storage, "save_meta", lambda m: None)
    chans = {c["id"]: c for c in M.load_channels()}
    assert chans[TR]["ikiz"] == EN and chans[EN]["ikiz"] == TR
    meta, q = _depo({"a": (900, 40), "b": (800, 40)})
    en = chans[EN]
    assert M._ikiz_idea(en, meta, q, BUGUN, 0) is None                                  # günün 1. videosu kendi videosu
    assert M._ikiz_idea(en, {}, q, BUGUN, 1) is None                                    # depo boş
    assert M._ikiz_idea(chans[TR], meta, q, BUGUN, 1) is None                           # İngilizcede iyi giden yok
    cevap = iter(['{"skip": "x"}', json.dumps(_ceviri())])
    monkeypatch.setattr(ideas, "_ask", lambda p: next(cevap))
    assert M._ikiz_idea(en, meta, q, BUGUN, 1)["ikiz"] == "b"
    assert [k["used"] for k in meta["ikiz"]] == [True, False]                           # atlanan bir daha denenmez
    def dead(p): raise RuntimeError("kota")
    monkeypatch.setattr(ideas, "_ask", dead)
    assert M._ikiz_idea(en, meta, q, BUGUN, 1) is None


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


def test_past_scene_keeps_pinned_footage():
    from fabrika import belgesel
    sp = ikiz.cevir(_kayit(), lambda p: json.dumps(_ceviri()))["spec"]
    sp["scenes"][0].update(gecmis=True, stock="old castle")
    belgesel.prepare_visuals(sp)
    assert sp["scenes"][1]["stock"] == "pixabay:22" and "stock" not in sp["scenes"][0]


def test_fact_card_is_translated():
    k = _kayit()
    k["scenes"][1]["bilgi"] = "30.000 °C"
    with pytest.raises(ValueError):                              # kart çevrilmediyse Türkçe kart İngilizce videoda kalmasın
        ikiz.cevir(k, lambda p: json.dumps(_ceviri()))
    c = _ceviri(); c["scenes"][1]["bilgi"] = "54,000 °F"
    assert ikiz.cevir(k, lambda p: json.dumps(c))["spec"]["scenes"][1]["bilgi"] == "54,000 °F"


def test_fact_card_stays_above_youtube_overlay():
    import re
    from pathlib import Path
    s = Path("fabrika/engine.html").read_text(encoding="utf-8")
    cap, up = int(re.search(r"const CAP_Y = (\d+)", s)[1]), int(re.search(r"y = CAP_Y - (\d+);", s)[1])
    assert cap - up + 68 < cap - 30 and cap + 30 < 1450          # y ~1450'den aşağısını YouTube kanal adı ve başlığı kapatır


def test_twin_is_skipped_when_channel_already_has_the_topic(monkeypatch):
    """25 Ara: İngilizce kanal 24 Ara'da "What if ocean salt covered all the land?" yayınlamıştı; ertesi gün Türkçedeki tuz videosunun ikizi
    "What if all the ocean's salt were spread over land?" diye aynı kanala çıktı (14 saatte 1 izlenme)."""
    from fabrika import ideas
    monkeypatch.setattr(M.storage, "save_meta", lambda m: None)
    en = {c["id"]: c for c in M.load_channels()}[EN]
    meta, q = _depo({"a": (900, 40), "b": (800, 40)}, {"e1": (360, 40)}, e1={"title": "What if ocean salt covered all the land?"})
    meta["perf_other"][EN]["perf"]["eski"] = {"title": "What if you fell into freezing water?", "views": 9, "age_h": 80}
    assert ikiz.basliklar(meta, q, EN, TR) == ["What if ocean salt covered all the land?", "What if you fell into freezing water?"]
    assert ikiz.basliklar({"channel_titles": ["Grokbot videosu"]}, q, TR, TR) == ["Video a", "Video b", "Grokbot videosu"]
    tuz = dict(_ceviri(), title="What if all the ocean's salt were spread over land?")
    sorulan, cevap = [], iter([json.dumps(tuz), json.dumps(_ceviri())])
    monkeypatch.setattr(ideas, "_ask", lambda p: sorulan.append(p) or next(cevap))
    idea = M._ikiz_idea(en, meta, q, BUGUN, 1)
    assert idea["ikiz"] == "b" and idea["title"] == "How hot is lightning inside?"          # aynı konu atlandı, sıradaki ikiz yapıldı
    assert [k["used"] for k in meta["ikiz"] if k["channel"] == TR] == [True, False]         # atlanan bir daha denenmez
    assert "What if ocean salt covered all the land?" in sorulan[0] and "same topic" in sorulan[0]   # çevirmen de kanalın başlıklarını görür
    assert "already published" not in ikiz.CEVIRI.format(dil="x", src="{}", mevcut="")      # başlık yoksa istem eskisi gibi
