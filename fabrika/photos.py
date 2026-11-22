"""Gerçek fotoğraflar: sahnedeki {"k":"photo","search":"..."} nesneleri için Wikimedia Commons'tan telifsiz görsel bulur ve indirir.
Yalnızca kamu malı (Public domain / PD), CC0 ve CC BY (kaynak gösterilerek) kabul edilir; CC BY-SA ve diğerleri alınmaz.
Kaynak bilgileri videonun YouTube açıklamasına eklenir. Görsel bulunamazsa nesne sahneden çıkarılır."""
import os
import re
import requests

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "FabrikaShorts/1.0 (https://github.com/srhtcnbz; educational shorts)"}
DIR = os.path.join(os.path.dirname(__file__), "_photos")
OK = re.compile(r"^(public domain|pd\b|pd-|cc0|cc by \d|cc-by-\d|cc by$)", re.I)


def _strip(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()[:80]


def find(query):
    """(url, lisans, sahip, sayfa) ya da None."""
    r = requests.get(API, headers=UA, timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280})
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = _strip(md.get("LicenseShortName", {}).get("value", ""))
        if not OK.match(lic) or "sa" in lic.lower().replace("usa", ""):
            continue
        if ii.get("width", 0) < 500 or ii.get("height", 0) < 400:
            continue
        return ii.get("thumburl") or ii.get("url"), lic, _strip(md.get("Artist", {}).get("value", "")) or "bilinmiyor", ii.get("descriptionurl", "")
    return None


def resolve(spec):
    """spec içindeki photo nesnelerine yerel dosya (src) bağlar; bulunamayanları çıkarır. Kaynak listesi döner."""
    os.makedirs(DIR, exist_ok=True)
    credits, cache = [], {}
    for i, sc in enumerate(spec.get("scenes", [])):
        objs = sc.get("objects")
        if not objs:
            continue
        keep = []
        for j, o in enumerate(objs):
            if o.get("k") != "photo":
                keep.append(o)
                continue
            q = o.get("search", "")
            try:
                hit = cache.get(q) or find(q)
            except Exception as e:
                print(f"fotoğraf aranamadı ({q}): {type(e).__name__}")
                hit = None
            if not hit:
                print(f"fotoğraf bulunamadı, nesne çıkarıldı: {q}")
                continue
            cache[q] = hit
            url, lic, who, page = hit
            name = f"p{i}_{j}.jpg"
            try:
                img = requests.get(url, headers=UA, timeout=60)
                img.raise_for_status()
                open(os.path.join(DIR, name), "wb").write(img.content)
            except Exception as e:
                print(f"fotoğraf indirilemedi ({q}): {type(e).__name__}")
                continue
            o["src"] = f"./_photos/{name}"
            keep.append(o)
            credits.append(f"{who} ({lic}), Wikimedia Commons: {page}")
        sc["objects"] = keep
        if sc.get("type") == "s3d" and not any(x.get("k") not in ("particles", "arrow", "orbitline") for x in keep):
            sc["objects"] = keep + [{"k": "particles", "kind": "dust", "n": 300}]   # boş kalmasın
    return list(dict.fromkeys(credits))
