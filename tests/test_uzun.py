import pytest
from fabrika import uzun

def _sc(n_ch=6, n_seg=7, words=30):
    return {"chapters": [{"title": f"B{c}", "segments": [{"say": "kelime " * words, "photo": "x" if s % 2 else None, "ai": None}
                                                       for s in range(n_seg)]} for c in range(n_ch)]}

def test_validate_ok_and_fills_visual():
    sc = uzun.validate(_sc())
    assert sc["words"] == 6 * 7 * 30
    assert all(s["photo"] or s["ai"] for c in sc["chapters"] for s in c["segments"])

def test_validate_rejects_short_or_wrong_shape():
    with pytest.raises(ValueError):
        uzun.validate(_sc(n_ch=3))
    with pytest.raises(ValueError):
        uzun.validate(_sc(words=5))

def test_stamp_and_description():
    assert uzun.stamp(0) == "0:00" and uzun.stamp(605.7) == "10:05"
    d = uzun.description({"description": "x", "ai_count": 2, "credits": ["foto"]}, [(0, "Giriş"), (61, "Buzdağı")])
    assert "1:01 Buzdağı" in d and "yapay zekâ" in d and "foto" in d
