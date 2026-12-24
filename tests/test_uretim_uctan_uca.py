"""25 Ara: main.generate() sahte senaryo ve render ile baştan sona; kuyruğa yazılan alanlar ve konu havuzu."""
import datetime as dt
import pytest
from fabrika import analytics, ideas, main, notify, storage, video


@pytest.mark.parametrize("kanal", [0, 1])
def test_generate(monkeypatch, tmp_path, kanal):
    ch = main.load_channels()[kanal]
    ana = main.load_channels()[0]
    for k in ("CLAUDE_CODE_OAUTH_TOKEN", "TG_TOKEN", "TG_CHAT_ID"):
        monkeypatch.setenv(k, "x")
    depo = {"meta": {"outliers_day": "x"}, "q": []}
    monkeypatch.setattr(storage, "load_meta", lambda: depo["meta"])
    monkeypatch.setattr(storage, "save_meta", lambda m: depo.__setitem__("meta", m))
    monkeypatch.setattr(storage, "load_queue", lambda: depo["q"])
    monkeypatch.setattr(storage, "save_queue", lambda q: depo.__setitem__("q", q))
    monkeypatch.setattr(storage, "put_file", lambda *a: None)
    from fabrika import outliers
    monkeypatch.setattr(outliers, "run", lambda **k: {})
    monkeypatch.setattr(outliers, "note", lambda *a: "")
    for ad in ("info", "send_for_review", "digest"):
        monkeypatch.setattr(notify, ad, lambda *a, **k: None)
    monkeypatch.setattr(main, "load_channels", lambda: [ana] + ([ch] if kanal else []))
    if kanal:                                                   # yalnız İngilizce kanal üretsin
        monkeypatch.setitem(ana, "videos_per_day", 0)

    class Saat(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 25, 20, 0, tzinfo=tz)
    monkeypatch.setattr(main.dt, "datetime", Saat)
    gorulen = {}

    def make_idea(c, history, **k):
        gorulen["havuz"] = list(ideas.HAVUZ[0])
        ideas.ADAYLAR[0] = [dict(soru="Seçilen açılış nedir böyle?", tutar=90), dict(soru="Pusula kuzeyi unutsaydı?", tutar=80)]
        return dict(title="Seçilen açılış nedir böyle?", caption="c", hashtags=[], claims=[], fallback=False, series=None,
                    spec={"brand_id": "tema_belgesel", "scenes": [dict(type="hook", say="Seçilen açılış nedir böyle?", dur=3, prompt="p", src="a.jpg"),
                                                                  dict(type="illus", say="b", dur=4, prompt="p", frames=["x.jpg"], stock="q", _stock_id="1")]})
    monkeypatch.setattr(ideas, "make_idea", make_idea)

    def render(c, idea):
        idea.update(score=6, weak=[], tarif=None)
        p = tmp_path / "v.mp4"; p.write_bytes(b"x")
        return str(p)
    monkeypatch.setattr(video, "render", render)
    main.generate()
    assert len(depo["q"]) == 1
    it = depo["q"][0]
    assert it["channel"] == ch["id"] and it["nesil"] == analytics.NESIL and it["hook_real"] is False and (it["real"], it["shots"]) == (1, 2)
    assert gorulen["havuz"] == ideas.HAVUZ_TOHUM[ch.get("language", "tr")]
    h = depo["meta"]["havuz"][ch["id"]]
    assert h[0] == "Pusula kuzeyi unutsaydı?" and "Seçilen açılış nedir böyle?" not in h and len(h) == len(gorulen["havuz"]) + 1
