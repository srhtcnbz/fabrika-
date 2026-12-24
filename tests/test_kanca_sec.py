"""25 Ara: açılış görselinden iki örnek üretilir, vaadi daha iyi gösteren seçilir."""
import pytest
from PIL import Image
from fabrika import illus, imggen


@pytest.fixture
def ort(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(illus, "DIR", str(tmp_path))
    monkeypatch.setattr(imggen, "slow", lambda: False)
    Image.new("RGB", (20, 36), (255, 0, 0)).save(tmp_path / "i_abc.jpg")
    n = []

    def gen(prompt, path, style=None):
        n.append(prompt)
        Image.new("RGB", (20, 36), (0, 0, 255)).save(path)
    monkeypatch.setattr(imggen, "generate", gen)
    spec = {"brand_id": "tema_belgesel", "scenes": [dict(type="hook", say="Akdeniz kurusa ne kalır?", prompt="dry seabed", bg_src="./_photos/i_abc.jpg")]}
    return tmp_path, spec, n


def _renk(p):
    return Image.open(p / "i_abc.jpg").getpixel((5, 5))


def test_ikinci_secilirse_dosya_degisir(ort):
    p, spec, n = ort
    assert illus.kanca_sec(spec, "s", lambda pr, image: '{"secim": 2}') == 2
    assert _renk(p)[2] > 200 and spec["scenes"][0]["bg_src"] == "./_photos/i_abc.jpg"
    assert illus.kanca_sec(spec, "s", None) is None and len(n) == 1          # aynı görsel için bir kez


def test_birinci_ya_da_hata(ort):
    p, spec, n = ort
    assert illus.kanca_sec(spec, "s", lambda pr, image: "bozuk") is None
    assert _renk(p)[0] > 200


def test_yavas_saglayicida_ve_gercek_cekimde_calismaz(ort, monkeypatch):
    p, spec, n = ort
    monkeypatch.setattr(imggen, "slow", lambda: True)
    assert illus.kanca_sec(spec, "s", None) is None
    monkeypatch.setattr(imggen, "slow", lambda: False)
    spec["scenes"][0]["frames"] = ["x.jpg"]
    assert illus.kanca_sec(spec, "s", None) is None and not n
