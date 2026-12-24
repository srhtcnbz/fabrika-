"""24 Ara: açılış ligi, İngilizce kanalın kendi verisi ve 8 adaylı açılış yarışı."""
from fabrika import analytics, ideas


def _perf(n, ad="v"):
    return {f"{ad}{i}": dict(title=f"{ad} {i}", views=100 + i, engaged_pct=10 + i, age_h=60) for i in range(n)}


def test_lig_tutana_gore():
    t = analytics.acilis_ligi(_perf(12))
    ust, alt = t.split("KAYDIRILAN AÇILIŞLAR:")
    assert "%21 · 111 izl. · v 11" in ust and "v 0" in alt and "v 0" not in ust
    assert analytics.acilis_ligi(_perf(9)) == ""


def test_ingilizce_kanal_kendi_verisi():
    meta = {"perf": _perf(12, "tr"), "perf_other": {"en": {"perf": _perf(6, "en")}}}
    b = analytics.learn_block(meta, "en", "ana")
    assert "EN İYİ GİDENLER" in b and "en 5" in b and "kardeş kanalın" in b and "tr 11" in b
    meta["perf_other"]["en"]["perf"] = _perf(12, "en")
    assert "tr " not in analytics.learn_block(meta, "en", "ana")
    assert analytics.learn_block({}, "en", "ana") == ""
    assert "tr 11" in analytics.learn_block(meta, "ana", "ana")


def test_yaris_iki_istemde_de(monkeypatch):
    import yaml
    chs = yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]
    monkeypatch.setitem(ideas.CINEMA, 0, True) if isinstance(ideas.CINEMA, dict) else monkeypatch.setattr(ideas, "CINEMA", [True])
    for ch in chs[:2]:
        assert "AÇILIŞ YARIŞI" in ideas._blueprint_prompt(ch, [])
