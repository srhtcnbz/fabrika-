"""Wikimedia fotoğraf yardımcısı: lisans süzgeci, fail-open, önbellek, kaynak satırı, spec doğrulaması. Ağ yok (requests taklit)."""
import struct
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrika import photos, spec as specmod  # noqa: E402


def png(w=800, h=600):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00" + b"\0" * 32


def page(idx, lic, w=1600, h=1000, mime="image/jpeg", artist="<a href='x'>Ada Lovelace</a>", title=None):
    md = {"Artist": {"value": artist}}
    if lic is not None:
        md["LicenseShortName"] = {"value": lic}
    return {"index": idx, "imageinfo": [{"thumburl": f"https://upload.example/{idx}.png", "url": f"https://upload.example/{idx}-full.png",
                                         "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{title or idx}.jpg",
                                         "width": w, "height": h, "mime": mime, "extmetadata": md}]}


class Resp:
    def __init__(self, js=None, content=b"", status=200):
        self._js, self.content, self.status = js, content, status

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"HTTP {self.status}")


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(photos, "DIR", str(tmp_path / "_photos"))
    monkeypatch.delenv("FABRIKA_PHOTOS", raising=False)


def fake_get(pages, data=None, calls=None, fail=None):
    def get(url, **kw):
        if calls is not None:
            calls.append(url)
        if fail:
            raise fail
        if "api.php" in url:
            return Resp({"query": {"pages": {str(p["index"]): p for p in pages}}})
        return Resp(content=png() if data is None else data)
    return get


# ---------------------------------------------------------------- lisans
@pytest.mark.parametrize("lic", ["Public domain", "Public Domain", "PD-USGov-NASA", "PD-old-100", "pd", "CC0", "CC0 1.0", "CC BY 4.0", "CC BY 2.0", "CC-BY-3.0", "CC BY"])
def test_license_accepts(lic):
    assert photos.license_ok(lic)


@pytest.mark.parametrize("lic", ["CC BY-SA 4.0", "CC BY-SA 3.0", "CC-BY-SA-2.5", "CC BY-NC 4.0", "CC BY-ND 2.0", "CC BY-NC-SA 4.0", "GFDL", "Fair use", "", None, "Copyrighted free use"])
def test_license_rejects(lic):
    assert not photos.license_ok(lic)


def test_find_skips_bad_license_missing_license_and_small(monkeypatch):
    pages = [page(1, "CC BY-SA 4.0"), page(2, None), page(3, "CC BY 4.0", w=300, h=200), page(4, "CC BY 4.0", mime="image/svg+xml"),
             page(5, "CC BY 4.0", title="Good")]
    monkeypatch.setattr(photos.requests, "get", fake_get(pages))
    hit = photos.find("anything")
    assert hit["license"] == "CC BY 4.0" and hit["author"] == "Ada Lovelace" and hit["page"].endswith("File:Good.jpg")


def test_find_none_when_nothing_acceptable(monkeypatch):
    monkeypatch.setattr(photos.requests, "get", fake_get([page(1, "CC BY-SA 4.0"), page(2, "CC BY 4.0", w=400, h=300)]))
    assert photos.find("x") is None


def test_fetch_rejects_tiny_downloaded_image(monkeypatch):
    monkeypatch.setattr(photos.requests, "get", fake_get([page(1, "CC0")], data=png(320, 240)))
    assert photos.fetch("tiny") is None and photos.cached("tiny") is None


def test_fetch_rejects_undecodable_bytes(monkeypatch):
    monkeypatch.setattr(photos.requests, "get", fake_get([page(1, "CC0")], data=b"<html>not an image</html>"))
    assert photos.fetch("junk") is None


def test_image_info():
    assert photos.image_info(png(640, 480)) == ("png", 640, 480)
    assert photos.image_info(b"garbage") is None and photos.image_info(b"") is None


# ---------------------------------------------------------------- fail-open
SPEC = {"brand_id": "hat_atolyesi", "scenes": [
    {"type": "hook", "dur": 3, "lines": ["a"], "bg_photo": "Apollo 17 Blue Marble Earth"},
    {"type": "diagram", "dur": 4, "elements": [{"k": "rect", "x": 1, "y": 1, "w": 5, "h": 5}, {"k": "rect", "x": 9, "y": 9, "w": 5, "h": 5},
                                               {"k": "photo", "search": "Great Pyramid of Giza"}], "caption": ["x"]},
    {"type": "outro", "dur": 3}]}


@pytest.mark.parametrize("err", [requests.ConnectionError("down"), requests.Timeout("slow"), ValueError("bad json")])
def test_resolve_fail_open_on_network_errors(monkeypatch, err):
    monkeypatch.setattr(photos.requests, "get", fake_get([], fail=err))
    spec = specmod.validate(SPEC, require_diagram=False)
    assert photos.resolve(spec) == []                       # fırlatmaz
    assert photos.photo_map(spec) == {}                      # src yok -> motor çizimle devam eder
    assert specmod.validate(spec, require_diagram=False)     # spec hâlâ geçerli


def test_resolve_fail_open_on_http_error_and_no_hit(monkeypatch):
    def get(url, **kw):
        return Resp(status=503)
    monkeypatch.setattr(photos.requests, "get", get)
    spec = specmod.validate(SPEC, require_diagram=False)
    assert photos.resolve(spec) == [] and photos.photo_map(spec) == {}
    monkeypatch.setattr(photos.requests, "get", fake_get([]))         # sonuç yok
    assert photos.resolve(spec) == [] and photos.photo_map(spec) == {}


def test_resolve_download_error_is_dropped(monkeypatch):
    def get(url, **kw):
        return Resp({"query": {"pages": {"1": page(1, "CC0")}}}) if "api.php" in url else Resp(status=404)
    monkeypatch.setattr(photos.requests, "get", get)
    spec = specmod.validate(SPEC, require_diagram=False)
    assert photos.resolve(spec) == [] and photos.photo_map(spec) == {}


def test_resolve_success_cache_and_no_redownload(monkeypatch):
    calls = []
    monkeypatch.setattr(photos.requests, "get", fake_get([page(1, "CC BY 4.0", title="Earth")], calls=calls))
    spec = specmod.validate(SPEC, require_diagram=False)
    lines = photos.resolve(spec)
    assert len(lines) == 2 or len(lines) == 1          # iki arama aynı sayfaya düşebilir (aynı kredi tekrarlanmaz)
    m = photos.photo_map(spec)
    assert set(m) == {"Apollo 17 Blue Marble Earth", "Great Pyramid of Giza"} and all(v.startswith("./_photos/") for v in m.values())
    assert all((Path(photos.DIR) / v.split("/")[-1]).is_file() for v in m.values())
    n = len(calls)
    photos.resolve(spec)                                # ikinci tur: önbellek, ağ yok
    assert len(calls) == n


def test_resolve_respects_disable_env(monkeypatch):
    monkeypatch.setenv("FABRIKA_PHOTOS", "0")
    monkeypatch.setattr(photos.requests, "get", lambda *a, **k: pytest.fail("ağa çıkmamalı"))
    assert photos.resolve(specmod.validate(SPEC, require_diagram=False)) == []
    monkeypatch.delenv("FABRIKA_PHOTOS")
    assert photos.resolve(specmod.validate(SPEC, require_diagram=False), ch={"video": {"photos": False}}) == []


def test_slug_is_stable_and_case_space_insensitive():
    assert photos.slug("Apollo 17  Earth") == photos.slug(" apollo 17 earth ") != photos.slug("apollo 17 moon")
    assert photos.slug("Türkçe Ğ") .isascii()


# ---------------------------------------------------------------- kaynak / caption
def test_credit_line_and_block_format():
    meta = {"author": "NASA", "license": "Public domain", "page": "https://commons.wikimedia.org/wiki/File:X.jpg"}
    line = photos.credit_line(meta)
    assert line == "NASA (Public domain) https://commons.wikimedia.org/wiki/File:X.jpg"
    assert photos.credits_block([line]) == "Görseller (Wikimedia Commons):\n• " + line
    assert photos.credits_block([line], "en").startswith("Images (Wikimedia Commons):")
    assert photos.credits_block([]) == ""


def test_apply_credits_appends_once_and_replaces():
    idea = {"caption": "Kısa açıklama."}
    photos.apply_credits(idea, ["A (CC0) u1"])
    assert idea["caption"] == "Kısa açıklama.\n\nGörseller (Wikimedia Commons):\n• A (CC0) u1" and idea["photo_credits"] == ["A (CC0) u1"]
    photos.apply_credits(idea, ["A (CC0) u1", "B (CC BY 4.0) u2"])       # ikinci kez: çoğalmaz, yenilenir
    assert idea["caption"].count("Görseller") == 1 and idea["caption"].count("•") == 2
    photos.apply_credits(idea, [])                                        # fotoğraf kalmadıysa blok kalkar
    assert idea["caption"] == "Kısa açıklama." and idea["photo_credits"] == []
    e = {"caption": ""}
    assert photos.apply_credits(e, ["A (CC0) u"]).startswith("Görseller")


def test_short_author():
    assert photos.short_author("NASA/Apollo 17 crew; taken by either Harrison Schmitt or Ron Evans") == "NASA/Apollo 17 crew"
    assert photos.short_author("<b>Ada</b> &amp; Bob") == "Ada & Bob"
    assert len(photos.short_author("x " * 80)) <= 46


# ---------------------------------------------------------------- spec doğrulaması
def test_validate_photo_kinds_and_bg():
    v = specmod.validate({"brand_id": "hat_atolyesi", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["a"], "photo": "  Great  Pyramid of Giza *x*  "},
        {"type": "s3d", "dur": 4, "objects": [{"k": "planet", "preset": "earth"}, {"k": "photo", "search": "Apollo 17 Earth", "w": 99}, {"k": "photo"}]},
        {"type": "diagram", "dur": 4, "elements": [{"k": "rect", "x": 0, "y": 0, "w": 9, "h": 9}, {"k": "rect", "x": 20, "y": 0, "w": 9, "h": 9},
                                                   {"k": "photo", "search": "TGV train", "w": 9999, "rot": 40}], "caption": ["x"]},
        {"type": "outro", "dur": 3, "bg_photo": "ignored on outro"}]})
    h, s3, d, o = v["scenes"]
    assert h["bg_photo"] == "Great Pyramid of Giza x"
    assert [x["k"] for x in s3["objects"]] == ["planet", "photo"] and s3["objects"][1]["w"] == 30        # arama olmayan foto atıldı
    ph = d["elements"][-1]
    assert ph["search"] == "TGV train" and ph["w"] <= 900 and ph["rot"] == 10
    assert "bg_photo" not in o


def test_photo_alone_does_not_make_a_scene():
    base = {"type": "s3d", "dur": 4, "objects": [{"k": "photo", "search": "Apollo 17 Earth"}, {"k": "particles"}]}
    v = specmod.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["a"]}, base, {"type": "fact", "dur": 3, "big": ["a"], "text": "t"},
                                     {"type": "outro", "dur": 3}]}, require_diagram=False)
    assert [s["type"] for s in v["scenes"]] == ["hook", "fact", "outro"]          # yalnız fotoğraflı s3d düştü
    d = {"type": "diagram", "dur": 4, "elements": [{"k": "rect", "x": 0, "y": 0, "w": 9, "h": 9}, {"k": "photo", "search": "TGV train"}]}
    v = specmod.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["a"]}, d, {"type": "fact", "dur": 3, "big": ["a"], "text": "t"},
                                     {"type": "outro", "dur": 3}]}, require_diagram=False)
    assert [s["type"] for s in v["scenes"]] == ["hook", "fact", "outro"]


def test_example_spec_needs_no_photos():
    import json
    ex = json.loads((Path(__file__).resolve().parent.parent / "fabrika" / "example_spec.json").read_text(encoding="utf-8"))
    assert photos.queries(ex) == []


# ---------------------------------------------------------------- otomatik öneri
def test_suggest_search_is_conservative():
    assert photos.suggest_search("Rayların altındaki balast neden taş?") == "railway track ballast"
    assert photos.suggest_search("Kara delikler nasıl oluşur?") == "M87 black hole Event Horizon Telescope"
    assert photos.suggest_search("Bunu biliyor muydun?") == ""
    assert photos.suggest_search("Yıldızlar neden parlar", ["Marmaray tüneli"]) == "Marmaray"   # açık özel ad
    assert photos.suggest_search("Yıldızlar neden parlar", ["Türkiye haritası"]) == ""           # Türkçe harfli ad: öneri yok
    assert photos.suggest_search("Why does Apollo 13 matter") == "Apollo 13"
    assert photos.suggest_search("Zihin", [], ["Mars'ın yüzeyi kırmızıdır"]) == "Mars surface Curiosity rover"


def test_add_suggestion_attaches_once():
    spec = specmod.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["Balast *neden*", "var?"]},
                                        {"type": "diagram", "dur": 4, "elements": [{"k": "rect", "x": 0, "y": 0, "w": 9, "h": 9}, {"k": "rect", "x": 20, "y": 0, "w": 9, "h": 9}], "caption": ["x"]},
                                        {"type": "outro", "dur": 3}]})
    assert photos.add_suggestion(spec, "Balast") == "railway track ballast"
    assert spec["scenes"][0]["bg_photo"] == "railway track ballast"
    assert photos.add_suggestion(spec, "Balast") is None                                  # zaten var: ikinci eklenmez
    spec2 = {"scenes": [{"type": "hook", "lines": ["x"], "objects": [{"k": "planet"}]}, {"type": "diagram", "elements": []}, {"type": "outro"}]}
    assert photos.add_suggestion(spec2, "Balast") and "bg_photo" not in spec2["scenes"][0] and spec2["scenes"][1]["bg_photo"]   # 3D kancaya değil, diagram'a
    assert photos.add_suggestion({"scenes": [{"type": "hook", "lines": ["x"]}]}, "Bunu biliyor muydun") is None


def test_resolve_suggest_failopen_keeps_drawn_scene(monkeypatch):
    monkeypatch.setattr(photos.requests, "get", fake_get([], fail=requests.ConnectionError("off")))
    spec = specmod.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["Balast"]}, {"type": "fact", "dur": 3, "big": ["a"], "text": "t"},
                                        {"type": "outro", "dur": 3}]}, require_diagram=False)
    assert photos.resolve(spec, title="Balast neden var", suggest=True) == [] and photos.photo_map(spec) == {}


def test_engine_has_caption_band_and_no_old_clamp():
    src = (Path(__file__).resolve().parent.parent / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert "1370" not in src and "BAND_TOP" in src and "LAB_MAX" in src and "DIM_MAX" in src
    assert "LAB_MAX" in src.split("function s3d")[1].split("function topTag")[0]          # 3B etiketler de aynı sınırda
