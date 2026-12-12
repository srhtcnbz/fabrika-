import os, shutil, subprocess, pytest
from fabrika import stock, spec as S, shots


def _v(dur, files):
    return {"duration": dur, "url": "https://www.pexels.com/video/1/", "user": {"name": "Ada"}, "video_files": files}


def test_choose_uses_ai_pick_and_zero_means_none(tmp_path, monkeypatch):
    monkeypatch.setattr(stock, "DIR", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    from PIL import Image
    import io
    buf = io.BytesIO(); Image.new("RGB", (360, 640), (9, 9, 9)).save(buf, "JPEG")

    class R:
        content = buf.getvalue()
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
    monkeypatch.setattr(stock.requests, "get", lambda *a, **k: R())
    c = [(dict(_v(9, []), image="http://x/1.jpg", id=k), {"link": "l"}) for k in range(3)]
    items = [({"say": "lazer", "stock": "laser"}, c), ({"say": "fosil", "stock": "fossil"}, c)]
    seen = {}
    def ask(prompt, image=None):
        seen["img"] = image
        return '{"secim": [3, 0]}'
    assert stock.choose(items, ask) == [2, None] and seen["img"].endswith("_stok_aday.jpg")
    assert stock.choose(items, lambda *a, **k: "bozuk") == [0, 0]        # yapay zekâ cevap veremezse ilk adaylar
    assert stock.choose(items, None) == [0, 0]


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
    monkeypatch.setattr(stock, "search", lambda q, need, n=4: [(_v(6, []), {"link": "u"})])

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


def test_rescue_query_when_no_candidate_fits(monkeypatch):
    monkeypatch.setattr(stock, "KEY", "x")
    asked = []
    def search(q, need, n=4):
        asked.append(q)
        return [(_v(9, []), {"link": q})]
    calls = iter(['{"secim": [0], "yeni": {"1": "meteor shower night sky"}}', '{"secim": [1]}'])
    monkeypatch.setattr(stock, "search", search)
    monkeypatch.setattr(stock, "choose", lambda items, ask, rescue=None: (rescue.update({0: "meteor shower night sky"}) or [None]) if rescue is not None else [0])
    got = {}
    monkeypatch.setattr(stock, "frames_for", lambda q, need, hit: got.setdefault("q", q) and (["a.jpg"] * 40, "Video: A / Pexels"))
    sp = {"scenes": [{"type": "illus", "dur": 4, "prompt": "p", "stock": "bright fireball meteor"}]}
    assert stock.resolve(sp, ask=lambda *a, **k: "") == ["Video: A / Pexels"]
    assert asked == ["bright fireball meteor", "meteor shower night sky"]
    assert sp["scenes"][0]["stock"] == "meteor shower night sky" and sp["scenes"][0]["frames"]


def test_choose_collects_rescue(tmp_path, monkeypatch):
    monkeypatch.setattr(stock, "DIR", str(tmp_path)); monkeypatch.chdir(tmp_path)
    from PIL import Image
    import io
    buf = io.BytesIO(); Image.new("RGB", (360, 640)).save(buf, "JPEG")

    class R:
        content = buf.getvalue()
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
    monkeypatch.setattr(stock.requests, "get", lambda *a, **k: R())
    c = [(dict(_v(9, []), image="u"), {"link": "l"})] * 2
    rescue = {}
    out = stock.choose([({"stock": "a b"}, c)], lambda *a, **k: '{"secim": [0], "yeni": {"1": "car headlights rain"}}', rescue)
    assert out == [None] and rescue == {0: "car headlights rain"}


def test_manual_pexels_id_skips_chooser(monkeypatch):
    monkeypatch.setattr(stock, "KEY", "x")
    monkeypatch.setattr(stock, "by_id", lambda vid, need: [(dict(_v(9, []), id=int(vid)), {"link": "l"})])
    monkeypatch.setattr(stock, "search", lambda q, need, n=4: stock.by_id(q.split(":")[1], need) if q.startswith("pexels:") else [(_v(9, []), {"link": "q"})] * 2)
    seen = []
    def ask(prompt, image=None):
        seen.append(prompt)
        return '{"secim": [2]}'
    items = [({"stock": "pexels:123"}, stock.search("pexels:123", 4)), ({"stock": "ocean"}, stock.search("ocean", 4))]
    monkeypatch.setattr(stock, "_sheet", lambda rows, path: path)
    class R:
        content = b""
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
    monkeypatch.setattr(stock.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr("builtins.open", lambda *a, **k: __import__("io").BytesIO())
    assert stock.choose(items, ask) == [0, 1]
    assert len(seen) == 1 and "pexels:123" not in seen[0] and "YER:" in seen[0]


def test_stock_1080p_and_env_rollback(monkeypatch):
    monkeypatch.delenv("FABRIKA_STOCK_RES", raising=False)
    monkeypatch.delenv("FABRIKA_STOCK_Q", raising=False)
    monkeypatch.delenv("FABRIKA_STOCK_CANDS", raising=False)
    assert stock._res() == (1080, 1920) and stock._quality() == 2 and stock._cands_n() == 6
    monkeypatch.setenv("FABRIKA_STOCK_RES", "720x1280")
    monkeypatch.setenv("FABRIKA_STOCK_Q", "4")
    monkeypatch.setenv("FABRIKA_STOCK_CANDS", "4")
    assert stock._res() == (720, 1280) and stock._quality() == 4 and stock._cands_n() == 4


def test_thumb_url_prefers_middle_video_picture():
    v = {"image": "http://x/first.jpg", "video_pictures": [
        {"picture": "http://x/p0.jpg"}, {"picture": "http://x/p1.jpg"}, {"picture": "http://x/p2.jpg"}
    ]}
    assert stock._thumb_url(v) == "http://x/p1.jpg"
    assert stock._thumb_url({"image": "http://x/first.jpg"}) == "http://x/first.jpg"


def test_pixabay_search_merge_and_manual_id(monkeypatch):
    monkeypatch.setattr(stock, "KEY", "")
    monkeypatch.setattr(stock, "PIXABAY_KEY", "pb")
    assert stock.available()

    pb_hit = {
        "id": 99, "duration": 12, "pageURL": "https://pixabay.com/videos/id-99/", "user": "Can",
        "videos": {"large": {"url": "https://cdn/pb.mp4", "width": 1080, "height": 1920, "thumbnail": "https://cdn/pb.jpg"}}
    }
    norm = stock._pixabay_norm(pb_hit)
    assert norm["id"] == "pixabay:99" and norm["source"] == "pixabay" and norm["image"] == "https://cdn/pb.jpg"
    assert stock._file(norm)["link"] == "https://cdn/pb.mp4"

    monkeypatch.setattr(stock, "KEY", "px")
    monkeypatch.setattr(stock, "_search_pexels", lambda q, need, n: [({"id": 1}, {"link": "p1"}), ({"id": 2}, {"link": "p2"})])
    monkeypatch.setattr(stock, "search_pixabay", lambda q, need, n: [(norm, {"link": "b1"}), (norm, {"link": "b2"})])
    merged = stock.search("ocean", 4, n=4)
    assert [f["link"] for _, f in merged] == ["p1", "b1", "p2", "b2"]

    assert stock.choose([({"stock": "pixabay:99"}, [(norm, {"link": "b1"})])], lambda *a, **k: "patlamamali") == [0]

