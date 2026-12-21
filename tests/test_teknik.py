"""Ölü videoların teknik durumu (21 Ara): 48 saatte 50 izlenme altında kalan videolarda YouTube'un kendi bildirdiği bir engel
(yükleme durumu, gizlilik, bölge engeli, yaş kısıtı, SD) ya da süre farkı var mı? Yalnız ölçüm."""
from fabrika.analytics import _iso_sec, tech, tech_lines

CLEAN = {"status": {"uploadStatus": "processed", "privacyStatus": "public", "madeForKids": False},
         "contentDetails": {"duration": "PT29S", "definition": "hd", "contentRating": {}}}


def test_iso_duration():
    assert _iso_sec("PT29S") == 29 and _iso_sec("PT1M2S") == 62 and _iso_sec("PT2M") == 120 and _iso_sec("PT1H") == 3600
    assert _iso_sec("P0D") == 0                      # canlı/işlenmemiş videoda YouTube böyle döner
    assert _iso_sec("") is None and _iso_sec(None) is None and _iso_sec("29") is None


def test_clean_video_has_no_flags():
    assert tech(CLEAN) == (29, [])
    assert tech({}) == (None, [])                    # parça gelmediyse işaret uydurma


def test_flags_name_what_youtube_reported():
    v = {"status": {"uploadStatus": "rejected", "rejectionReason": "duplicate", "privacyStatus": "private", "madeForKids": True},
         "contentDetails": {"duration": "PT1M5S", "definition": "sd", "contentRating": {"ytRating": "ytAgeRestricted"},
                            "regionRestriction": {"blocked": ["DE", "FR"]}}}
    dur, flags = tech(v)
    assert dur == 65
    assert flags == ["yükleme: rejected (duplicate)", "gizlilik: private", "çocuklara özel", "2 ülkede engelli", "yaş kısıtı", "SD çözünürlük"]
    assert tech({"contentDetails": {"regionRestriction": {"allowed": []}}})[1] == ["yalnız 0 ülkede açık"]


def _p(views, age, dur=29, flags=None, **kw):
    p = {"views": views, "age_h": age, "dur": dur, "title": f"v{views}", "source": "fabrika", **kw}
    if flags:
        p["tech"] = flags
    return p


def test_lines_compare_dead_and_distributed():
    perf = {"a": _p(5, 60, 31), "b": _p(11, 70, 33, ["2 ülkede engelli"]), "c": _p(900, 80, 28), "d": _p(400, 90, 29), "e": _p(300, 50, 30),
            "yeni": _p(3, 10, 30), "eski": {"views": 2, "age_h": 99}}       # 48 saatini doldurmayan ve süre verisi olmayan sayılmaz
    lines = tech_lines(perf)
    assert lines[0] == ("🔧 Teknik durum: ölü 2 videonun 1 tanesinde, dağıtılan 3 videonun 0 tanesinde YouTube işareti var; "
                        "süre medyanı ölü 33 sn / dağıtılan 29 sn")
    assert lines[1:] == ["   • 11 izl. (70 sa) 2 ülkede engelli - v11"]


def test_flagged_fresh_video_is_listed_and_empty_data_is_silent():
    assert tech_lines({}) == [] and tech_lines(None) == [] and tech_lines({"x": {"views": 1, "age_h": 80}}) == []
    lines = tech_lines({"n": _p(0, 2, 29, ["yükleme: uploaded"])})
    assert lines[0].startswith("🔧 Teknik durum: ölü 0 videonun 0") and "süre medyanı" not in lines[0]
    assert lines[1] == "   • 0 izl. (2 sa) yükleme: uploaded - v0"


def test_other_system_videos_do_not_enter_the_comparison():
    lines = tech_lines({"g": _p(4, 200, 55, source="diğer"), "f": _p(700, 60, 29)})
    assert "ölü 0 videonun" in lines[0] and "dağıtılan 1 videonun" in lines[0]
