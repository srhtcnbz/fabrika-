import os, shutil, subprocess, pytest
from fabrika import stock, spec as S, shots


def _v(dur, files):
    return {"duration": dur, "url": "https://www.pexels.com/video/1/", "user": {"name": "Ada"}, "video_files": files}


def test_pick_prefers_vertical_full_hd():
    a = {"file_type": "video/mp4", "width": 1920, "height": 1080, "link": "yatay"}
    b = {"file_type": "video/mp4", "width": 720, "height": 1280, "link": "hd"}
    c = {"file_type": "video/mp4", "width": 1080, "height": 1920, "link": "fhd"}
    assert stock.pick([_v(10, [a, b, c])], 4)[1]["link"] == "fhd"
    assert stock.pick([_v(10, [a])], 4) is None                       # yatay yok
    assert stock.pick([_v(3, [c])], 4) is None                        # sahneden kısa


def test_spec_keeps_stock_and_frames():
    v = S.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["Ay neden", "*uzaklaşıyor?*"], "prompt": "a full moon over the sea", "stock": "full moon ocean"},
                               {"type": "illus", "dur": 4, "prompt": "ocean waves at night", "stock": "ocean waves night",
                                "frames": ["./_photos/v_x/0001.jpg"], "fps_v": 30},
                               {"type": "outro", "dur": 3, "text": "Son."}]})
    assert v["scenes"][0]["stock"] == "full moon ocean"
    assert v["scenes"][1]["frames"] == ["./_photos/v_x/0001.jpg"] and v["scenes"][1]["fps_v"] == 30


def test_split_continues_video():
    sp = {"scenes": [{"type": "illus", "dur": 6.0, "prompt": "waves", "frames": ["a"], "motion": "zoom_in",
                      "words": [[0.2, 0.6, "a"], [2.0, 2.4, "b"], [3.5, 3.9, "c"], [5.0, 5.4, "d"]]}]}
    shots.split_long(sp)
    if len(sp["scenes"]) == 2:
        assert sp["scenes"][1]["t0f"] == pytest.approx(sp["scenes"][0]["dur"])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")
def test_resolve_extracts_frames(tmp_path, monkeypatch):
    clip = str(tmp_path / "c.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1080x1920:rate=30:duration=6", "-pix_fmt", "yuv420p", clip], check=True)
    monkeypatch.setattr(stock, "KEY", "x")
    monkeypatch.setattr(stock, "DIR", str(tmp_path / "ph"))
    monkeypatch.setattr(stock, "search", lambda q, need: (_v(6, []), {"link": "u"}))

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
        def iter_content(self, n): yield open(clip, "rb").read()
    monkeypatch.setattr(stock.requests, "get", lambda *a, **k: R())
    sp = {"scenes": [{"type": "illus", "dur": 3.0, "prompt": "p", "stock": "ocean waves"}, {"type": "illus", "dur": 3.0, "prompt": "p"}]}
    credits = stock.resolve(sp)
    sc = sp["scenes"][0]
    assert credits == ["Video: Ada / Pexels"] and len(sc["frames"]) >= 90 and sc["src"] == sc["frames"][0]
    assert "frames" not in sp["scenes"][1]
    assert stock.resolve({"scenes": [{"type": "illus", "dur": 3.0, "prompt": "p", "stock": "ocean waves"}]}) == credits   # önbellek


def test_no_key_is_silent(monkeypatch):
    monkeypatch.setattr(stock, "KEY", "")
    sp = {"scenes": [{"type": "illus", "dur": 3, "prompt": "p", "stock": "x y"}]}
    assert stock.resolve(sp) == [] and "frames" not in sp["scenes"][0]
