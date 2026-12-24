"""24 Ara: öz denetim gerçek çekimi atmasın, puanı düşüren düzeltme yayınlanmasın."""
import copy
import pytest
from fabrika import belgesel, ideas, render_scenes, stock, tts, video


def _spec(real, n=6):
    sc = [dict(type="illus", say=f"cümle {i}", dur=5, prompt="p") for i in range(n)]
    sc[0]["type"], sc[-1]["type"] = "hook", "outro"
    for i in real:
        sc[i].update(stock=f"q{i}", frames=[f"{i}.jpg"], fps_v=30, _stock_id=str(i))
    return {"brand_id": "tema_belgesel", "scenes": sc}


def _real(spec):
    return [i for i, s in enumerate(spec["scenes"]) if s.get("frames")]


def test_geri_koyar_en_aza_kadar(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    old, new = _spec([0, 1, 2, 3, 5]), _spec([0, 1])
    new["scenes"][5]["stock"] = "daha dar sorgu"            # denetçi hâlâ gerçek çekim istiyor: önce bu
    assert belgesel.keep_footage(new, old) == 2
    assert _real(new) == [0, 1, 2, 5]
    assert new["scenes"][5]["bg_src"] == "5.jpg" and new["scenes"][2]["src"] == "2.jpg"
    assert belgesel.keep_footage(new, old) == 0


def test_gecmis_tekrar_ve_farkli_metin_geri_gelmez(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    old, new = _spec([1, 2, 3]), _spec([0])
    new["scenes"][1]["gecmis"] = True
    new["scenes"][2]["say"] = "başka"
    new["scenes"][0]["_stock_id"] = "3"                     # aynı klip başka sahnede kullanılıyor
    assert belgesel.keep_footage(new, old) == 0
    assert belgesel.keep_footage(_spec([]), _spec([1], n=5)) == 0
    monkeypatch.setenv("FABRIKA_MIN_STOCK", "0")
    assert belgesel.keep_footage(_spec([]), _spec([1, 2])) == 0


class Dur(Exception):
    pass


def _kos(monkeypatch, puanlar):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    it = iter(puanlar)

    def critique(spec, sheet, notes=None):
        p = next(it)
        ideas.LAST_SCORE = {"score": p, "weak": [f"z{p}"]}
        f = copy.deepcopy(spec)
        for s in f["scenes"]:
            for k in ("frames", "fps_v", "_stock_id", "src", "bg_src"):
                s.pop(k, None)
            s["stock"] = f"tur{p}"
        return f, ["x"]

    monkeypatch.setattr(ideas, "critique", critique)
    monkeypatch.setattr(render_scenes, "contact_sheet", lambda *a: "x.jpg")
    monkeypatch.setattr(stock, "resolve", lambda *a, **k: [])      # yeni sorgular hiçbir şey bulamıyor
    monkeypatch.setattr(video, "ai_clip_fallback", lambda s: 0)
    monkeypatch.setattr(video, "_photos_step", lambda *a: None)
    from fabrika import illus
    monkeypatch.setattr(illus, "resolve", lambda *a: False)
    monkeypatch.setattr(illus, "missing", lambda *a: 0)
    monkeypatch.setattr(tts, "synth", lambda *a: (_ for _ in ()).throw(Dur()))
    idea = {"title": "t", "spec": _spec([0, 1, 2, 3])}
    with pytest.raises(Dur):
        video._render_blueprint({"video": {"voice": True, "review_rounds": 2}}, idea)
    return idea


def test_dongude_cekim_kalir(monkeypatch):
    idea = _kos(monkeypatch, [5, 5])
    assert _real(idea["spec"]) == [0, 1, 2, 3]


def test_puan_dusurse_onceki_surum(monkeypatch):
    idea = _kos(monkeypatch, [6, 5])
    assert idea["score"] == 6 and idea["weak"] == ["z6"]
    assert idea["spec"]["scenes"][0]["stock"] == "q0"


def test_son_tur_duzeltmesi_uygulanmaz(monkeypatch):
    idea = _kos(monkeypatch, [5, 6])                          # üçüncü puan istenirse StopIteration ile düşer
    assert idea["score"] == 6 and idea["spec"]["scenes"][4]["stock"] == "tur5"


def test_kaynak_yalniz_son_hal():
    s = _spec([0, 1])
    s["scenes"][0]["_credit"], s["scenes"][1]["_credit"], s["scenes"][2]["_credit"] = "Video: A / Pexels", "Video: A / Pexels", "Video: ESKİ / Pexels"
    idea = {"caption": "Açıklama."}
    video.kaynak_yaz(idea, s)
    assert idea["caption"] == "Açıklama.\n\nVideo: A / Pexels" and idea["stock_credits"] == ["Video: A / Pexels"]
    bos = {"caption": "Açıklama."}
    video.kaynak_yaz(bos, _spec([]))
    assert bos == {"caption": "Açıklama."}


def test_gecmis_sahnenin_kendi_cekimi_geri_gelir(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    old, new = _spec([1]), _spec([])
    old["scenes"][1]["gecmis"] = new["scenes"][1]["gecmis"] = True      # çekim zaten geçmiş sahnesi için seçilmişti
    assert belgesel.keep_footage(new, old) == 1 and _real(new) == [1]
