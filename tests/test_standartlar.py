import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrika import standartlar as S  # noqa: E402
from fabrika import spec as specmod  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _spec(durs, hook="Ya Ay yok olsaydı?", lines=("YA AY", "YOK OLSAYDI?")):
    sc = [{"type": "hook", "dur": durs[0], "lines": list(lines), "say": hook}]
    sc += [{"type": "s3d", "dur": d, "say": "Ama peki neden bu böyle?"} for d in durs[1:-1]]
    sc += [{"type": "outro", "dur": durs[-1], "say": "Bitti."}]
    return {"scenes": sc}


def test_every_rule_has_level():
    assert set(S.SEVIYE.values()) <= {"zorunlu", "tavsiye"}
    assert S.SEVIYE["lufs"] == "zorunlu" and S.SEVIYE["loop"] == "tavsiye"


def test_thresholds_match_report():
    assert (S.FORMAT["width"], S.FORMAT["height"]) == (1080, 1920)
    assert S.SES["lufs_hedef"] == -12 and S.SES["tolerans"] == 2.5 and S.SES["true_peak_max_dbtp"] == -1
    assert S.RITIM["ort_cekim_min_s"] == 2 and S.RITIM["ort_cekim_max_s"] == 5
    assert S.ALTYAZI["kelime_ekran_max"] == 4 and S.ALTYAZI["y_orani"] == (0.70, 0.82)
    assert S.ALTYAZI["y_orani"][0] <= S.ALTYAZI["y_orani_hedef"] <= S.ALTYAZI["y_orani"][1]
    # motor sabiti H*oran ile aynı olmalı
    html = (ROOT / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert f"CAP_Y = {round(1920 * S.ALTYAZI['y_orani_hedef'])}" in html


def test_good_spec_has_no_violations():
    assert S.kontrol_spec(_spec([3, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 2.5])) == []


def test_slow_pacing_and_duration_flagged():
    ids = {b["id"] for b in S.kontrol_spec(_spec([8, 8, 8]))}
    assert "cekim_suresi" in ids
    assert any(b["id"] == "sure" for b in S.kontrol_spec(_spec([2, 2, 2])))        # 6 sn < 22 sn
    assert any(b["durum"] == "basarisiz" for b in S.kontrol_spec(_spec([8, 8, 8])))


def test_hook_must_be_question_and_4_to_8_words():
    b = S.kontrol_spec(_spec([3.5] * 8, hook="Ay Dünya'nın uydusudur.", lines=("AY", "UYDU")))
    ids = {x["id"] for x in b}
    assert "izlenebilirlik_tek_fikir" in ids and "ilk_metin" in ids


def test_never_raises_on_garbage():
    assert S.kontrol_spec({}) and S.kontrol_spec({"scenes": [{}]}) is not None


def test_engine_settings_exposed():
    m = S.motor_ayarlari()
    assert m["altyazi"]["max_kelime"] == 4 and m["gorsel"]["kontrast"] > 1 and m["loop_karisim_s"] > 0


def test_example_viral_spec_validates_and_passes_spec_lint():
    raw = json.loads((ROOT / "fabrika" / "example_spec_viral.json").read_text(encoding="utf-8"))
    v = specmod.validate(raw)
    assert v["loop"] == "punchline" and len(v["scenes"]) >= 8
    assert not [b for b in S.kontrol_spec(v) if b["durum"] == "basarisiz" and b["id"] != "sure"]   # süre: TTS uzatınca hedefe girer
