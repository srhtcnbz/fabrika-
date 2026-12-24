"""24 Ara: yatay 4K stok, dikey adayların yanında aday olur ve ortadan kırpılır."""
import subprocess
import pytest
from fabrika import stock


def _v(i, *wh, dur=10):
    return {"id": i, "duration": dur, "video_files": [{"file_type": "video/mp4", "width": w, "height": h, "link": f"{i}-{h}"} for w, h in wh]}


def test_dosya_secimi():
    v = _v(1, (1920, 1080), (2560, 1440), (3840, 2160))
    assert stock._file(v) is None and stock._file_yatay(v)["height"] == 2160
    assert stock._file_yatay(_v(1, (1920, 1080))) is None           # 1080 yatay: kırpınca bulanık
    assert stock._file_yatay(_v(1, (2160, 3840))) is None


@pytest.fixture
def ag(monkeypatch):
    monkeypatch.setattr(stock, "KEY", "k")
    monkeypatch.setattr(stock, "PIXABAY_KEY", "p")
    monkeypatch.delenv("FABRIKA_STOCK_YATAY", raising=False)
    monkeypatch.setattr(stock, "_search_pexels", lambda q, need, n, exclude=None, yatay=False:
                        [(_v(f"y{i}"), {}) for i in range(n)] if yatay else [(_v(f"d{i}"), {}) for i in range(2)])
    monkeypatch.setattr(stock, "search_pixabay", lambda q, need, n=None, exclude=None, yatay=False:
                        [(_v("pb"), {})] if yatay else [])


def test_dikeyden_sonra_yatay(ag, monkeypatch):
    ids = [v["id"] for v, _ in stock.search("spacewalk", 4)]
    assert ids == ["d0", "d1", "y0", "pb", "y1"]
    assert [v["id"] for v, _ in stock.search("spacewalk", 4, 1)] == ["d0"]
    monkeypatch.setenv("FABRIKA_STOCK_YATAY", "0")
    assert len(stock.search("spacewalk", 4)) == 2


def test_yatay_hata_dikeyi_bozmaz(ag, monkeypatch):
    eski = stock._search_pexels
    monkeypatch.setattr(stock, "_search_pexels", lambda *a, yatay=False, **k: (_ for _ in ()).throw(OSError()) if yatay else eski(*a, **k))
    assert [v["id"] for v, _ in stock.search("x", 4)] == ["d0", "d1", "pb"]


def test_yatay_video_dikey_kareye_kirpilir(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(stock, "DIR", str(tmp_path))
    src = str(tmp_path / "a.mp4")
    subprocess.run([stock._ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "testsrc=s=2560x1440:r=10", "-t", "5", src], check=True)
    kare = stock.extract_frames_from_file(src, "k", 3)
    assert Image.open(tmp_path / "v_k" / kare[0].split("/")[-1]).size == (1080, 1920)
