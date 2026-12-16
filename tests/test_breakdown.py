"""Biçim, yayın saati ve abone hızı ölçümü (16 Ara): 48 saatini dolduran Fabrika videoları gruplanır; küçük grup ve genç video girmez."""
from fabrika.analytics import _is_belgesel, _tr_hour, breakdown, breakdown_lines, pace_line


def v(views, hour, belgesel=False, age=100, engaged=None, source="fabrika"):
    p = dict(title="t", views=views, age_h=age, pub_h=hour, belgesel=belgesel, source=source)
    if engaged is not None:
        p["engaged_pct"] = engaged
    return p


def _perf():
    rows = [v(1000, 16, engaged=40), v(950, 16, engaged=30), v(3, 16, engaged=100),          # önceki tarz, 16:00
            v(400, 18, True, engaged=20), v(200, 18, True, engaged=30), v(900, 18, True),     # belgesel, 18:00
            v(5000, 20, True), v(4000, 20),                                                   # 20:00: 2 video, grup olmaz
            v(9999, 16, True, age=20),                                                        # 48 saatini doldurmadı
            v(8888, 16, source="diğer")]                                                      # Grokbot videosu
    return {i: p for i, p in enumerate(rows)}


def test_groups_by_format_and_slot():
    fmt, slot = breakdown(_perf())
    assert fmt["önceki tarz"] == dict(n=4, median=1000, dead=1, seed=3, engaged=35.0)      # ölü videonun %100'ü ortalamaya girmez
    assert fmt["belgesel"] == dict(n=4, median=900, dead=0, seed=2, engaged=25.0)
    assert set(slot) == {16, 18} and slot[16]["n"] == 3 and slot[18]["median"] == 400


def test_lines_need_two_groups():
    lines = breakdown_lines(_perf())
    assert lines[0].startswith("🎬 Biçim") and "belgesel: 4 video, medyan 900" in lines[0] and "geçilmeyen %25.0" in lines[0]
    assert lines[1].startswith("🕐 Yayın saati") and "16: 3 video" in lines[1] and "20:" not in lines[1]
    assert breakdown_lines({i: v(100, 16) for i in range(5)}) == []      # tek biçim, tek saat: karşılaştırma yok
    assert breakdown_lines(None) == [] and breakdown_lines({"a": dict(views=5, age_h=90)}) == []   # eski kayıtta pub_h yok


def test_tr_hour_and_belgesel_flag():
    assert _tr_hour("2026-12-15T17:01:00Z") == 20 and _tr_hour("2026-12-08T21:57:00Z") == 0
    assert _is_belgesel({"belgesel": True}) and _is_belgesel({"theme": "tema_belgesel"}) and _is_belgesel({"spec": {"brand_id": "tema_belgesel"}})
    assert not _is_belgesel({"source": "diğer"}) and not _is_belgesel({"theme": "tema_poster", "spec": None})


def test_pace_line():
    hist = {"2026-12-01": 10, "2026-12-09": 34, "2026-12-13": 44, "2026-12-16": 48}
    assert pace_line(hist) == "📈 Abone hızı: 7 günde +14 (2.0/gün), şimdi 48; 500 aboneye bu hızla ~226 gün"
    assert pace_line({"2026-12-15": 48, "2026-12-16": 48}).endswith("bu hızla 500 aboneye ulaşılamaz")
    assert "1000 aboneye" in pace_line({"2026-12-15": 598, "2026-12-16": 600})
    assert pace_line({"2026-12-16": 48}) == "" and pace_line(None) == ""
