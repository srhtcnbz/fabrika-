"""11 Ara: FLUX.2 klein (dikey, keskin) ve NASA arşivi (Commons'ta yoksa ikinci kaynak). Ağ yok."""
import base64
import struct

import pytest
import requests

from fabrika import imggen, photos


def png(w=1600, h=1200):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00" + b"\0" * 32


class R:
    def __init__(self, status=200, js=None, content=b"", ctype="application/json", text=""):
        self.status_code, self._js, self.content, self.headers, self.text = status, js, content, {"content-type": ctype}, text

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


# ---------------------------------------------------------------- FLUX.2
def test_cf_size_keeps_orientation_and_tile_budget():
    assert imggen.cf_size((768, 1344)) == (864, 1536)
    w, h = imggen.cf_size((1344, 768))
    assert w == 1536 and h == 864 and w % 16 == 0 and h % 16 == 0


def test_flux2_multipart_and_base64(monkeypatch, tmp_path):
    monkeypatch.setattr(imggen, "CF_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
    seen = {}

    def post(url, headers=None, files=None, json=None, timeout=None):
        seen.update(url=url, files=files, json=json)
        return R(js={"result": {"image": base64.b64encode(b"J" * 9000).decode()}})
    monkeypatch.setattr(imggen.requests, "post", post)
    out = tmp_path / "a.jpg"
    assert imggen._cloudflare("a rover", str(out), "style", (768, 1344)) == "@cf/black-forest-labs/flux-2-klein-4b"
    assert seen["url"].endswith("flux-2-klein-4b") and seen["json"] is None
    assert seen["files"]["width"] == (None, "864") and seen["files"]["height"] == (None, "1536")
    assert out.read_bytes() == b"J" * 9000


def test_flux2_error_falls_back_to_flux1(monkeypatch, tmp_path):
    monkeypatch.setattr(imggen, "CF_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
    urls = []

    def post(url, headers=None, files=None, json=None, timeout=None):
        urls.append(url)
        if "flux-2" in url:
            return R(400, text="bad input")
        return R(js={"result": {"image": base64.b64encode(b"S" * 9000).decode()}})
    monkeypatch.setattr(imggen.requests, "post", post)
    assert imggen._cloudflare("x", str(tmp_path / "b.jpg"), "s") == imggen.CF_FLUX1
    assert len(urls) == 2


def test_flux2_quota_raises_for_pollinations(monkeypatch, tmp_path):
    monkeypatch.setattr(imggen, "CF_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
    monkeypatch.setattr(imggen.requests, "post", lambda *a, **k: R(429, text="you have used up your daily free allocation"))
    with pytest.raises(RuntimeError, match="daily free allocation"):
        imggen._cloudflare("x", str(tmp_path / "c.jpg"), "s")


def test_flux1_still_selectable(monkeypatch, tmp_path):
    monkeypatch.setattr(imggen, "CF_MODEL", imggen.CF_FLUX1)
    calls = []
    monkeypatch.setattr(imggen.requests, "post", lambda url, **k: calls.append((url, k.get("json"))) or
                        R(js={"result": {"image": base64.b64encode(b"Z" * 9000).decode()}}))
    imggen._cloudflare("x", str(tmp_path / "d.jpg"), "s")
    assert len(calls) == 1 and calls[0][1]["steps"] == 8


# ---------------------------------------------------------------- NASA
@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(photos, "DIR", str(tmp_path / "_photos"))
    monkeypatch.setattr(photos, "NASA_ON", True)


def nasa_item(nid, center="JPL", title="Saturn rings", desc="Cassini view of the rings", kw=("Saturn",)):
    return {"data": [{"nasa_id": nid, "center": center, "media_type": "image", "title": title, "description": desc, "keywords": list(kw)}]}


def nasa_get(items, commons_pages=None, calls=None):
    def get(url, **kw):
        if calls is not None:
            calls.append(url)
        if "commons.wikimedia.org" in url:
            return R(js={"query": {"pages": commons_pages or {}}})
        if url.endswith("/search"):
            return R(js={"collection": {"items": items}})
        if "/asset/" in url:
            nid = url.rsplit("/", 1)[1]
            return R(js={"collection": {"items": [{"href": f"http://images-assets.nasa.gov/image/{nid}/{nid}~thumb.jpg"},
                                                  {"href": f"http://images-assets.nasa.gov/image/{nid}/{nid}~large.jpg"}]}})
        return R(content=png())
    return get


@pytest.mark.parametrize("d,ok", [
    ({"nasa_id": "a", "center": "JPL", "media_type": "image", "title": "Saturn"}, True),
    ({"nasa_id": "a", "center": "", "media_type": "image", "title": "Saturn"}, False),
    ({"nasa_id": "a", "center": "JSC", "media_type": "image", "title": "Astronaut portrait"}, False),
    ({"nasa_id": "a", "center": "HQ", "media_type": "image", "title": "Launch", "description": "Photo credit: Getty Images"}, False),
    ({"nasa_id": "a", "center": "HQ", "media_type": "image", "title": "Eclipse", "description": "© John Doe"}, False),
    ({"nasa_id": "a", "center": "GSFC", "media_type": "video", "title": "Sun"}, False),
])
def test_nasa_filter(d, ok):
    assert photos.nasa_ok(d) is ok


def test_commons_miss_falls_back_to_nasa(cache, monkeypatch):
    calls = []
    monkeypatch.setattr(photos.requests, "get", nasa_get([nasa_item("bad", title="Crew portrait"), nasa_item("PIA1")], calls=calls))
    meta = photos.fetch("Saturn rings Cassini")
    assert meta and meta["license"] == "Public domain (NASA)" and meta["author"] == "NASA/JPL"
    assert meta["page"] == "https://images.nasa.gov/details/PIA1"
    assert any(u.startswith("https://images-assets.nasa.gov/image/PIA1/PIA1~large.jpg") for u in calls)
    assert photos.credits_block([photos.credit_line(meta)]).startswith("Görseller (NASA):")


def test_commons_hit_skips_nasa(cache, monkeypatch):
    calls = []
    page = {"1": {"index": 1, "imageinfo": [{"thumburl": "https://upload.example/1.png", "descriptionurl": "https://commons.wikimedia.org/wiki/File:1.jpg",
                                              "width": 1600, "height": 1000, "mime": "image/png",
                                              "extmetadata": {"LicenseShortName": {"value": "Public domain"}, "Artist": {"value": "NASA"}}}]}}
    monkeypatch.setattr(photos.requests, "get", nasa_get([nasa_item("PIA1")], commons_pages=page, calls=calls))
    meta = photos.fetch("Saturn rings")
    assert meta and "commons" in meta["page"] and not any("nasa.gov" in u for u in calls)


def test_nasa_down_is_fail_open(cache, monkeypatch):
    def get(url, **kw):
        if "commons" in url:
            return R(js={"query": {"pages": {}}})
        raise requests.ConnectionError("403")
    monkeypatch.setattr(photos.requests, "get", get)
    assert photos.fetch("Saturn rings") is None


def test_nasa_disabled(cache, monkeypatch):
    monkeypatch.setattr(photos, "NASA_ON", False)
    calls = []
    monkeypatch.setattr(photos.requests, "get", nasa_get([nasa_item("PIA1")], calls=calls))
    assert photos.fetch("Saturn rings") is None and not any("nasa.gov" in u for u in calls)


def test_mixed_credit_header_and_block_replaced():
    lines = ["Ada (CC BY 4.0) https://commons.wikimedia.org/wiki/File:a.jpg", "NASA/JPL (Public domain (NASA)) https://images.nasa.gov/details/PIA1"]
    assert photos.credits_block(lines).startswith("Görseller (Wikimedia Commons, NASA):")
    idea = {"caption": "Metin\n\nGörseller (Wikimedia Commons, NASA):\n• eski"}
    photos.apply_credits(idea, lines[:1])
    assert idea["caption"].count("Görseller") == 1 and "eski" not in idea["caption"]


def test_nasa_only_for_space_queries(cache, monkeypatch):
    calls = []
    monkeypatch.setattr(photos.requests, "get", nasa_get([nasa_item("PIA1")], calls=calls))
    assert photos.fetch("great white shark") is None and not any("nasa.gov" in u for u in calls)
    assert photos.nasa_topic("Jupiter Juno spacecraft image") and photos.nasa_topic("aurora borealis") and not photos.nasa_topic("Great Pyramid of Giza")
