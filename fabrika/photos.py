"""Gerçek fotoğraflar (Wikimedia Commons; bulunamazsa NASA Görüntü ve Video Kütüphanesi; ikisi de ücretsiz, anahtarsız).
Sahne spec'indeki {"k":"photo","search":"..."} (s3d nesnesi / diagram elemanı) ve sahne "bg_photo" alanı için
Commons'ta arama yapar, uygun lisanslıyı fabrika/_photos/ altına önbelleğe indirir.
Kabul: Public domain / PD / CC0 / CC BY. CC BY-SA, NC, ND ve diğerleri alınmaz.
FAIL-OPEN: hiçbir hata dışarı fırlamaz; fotoğraf yoksa sahne çizimle devam eder.
Spec'e yol yazılmaz: render yalnızca önbellekten okur (photo_map), kaynaklar idea["caption"]'a eklenir."""
import hashlib
import html
import json
import os
import re
import struct
import time
import unicodedata

import requests

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "FabrikaShorts/1.1 (https://github.com/srhtcnbz; educational shorts; Wikimedia Commons API client)"}
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_photos")
OK_LIC = re.compile(r"^(public domain|pd\b|pd-|cc0|cc[ -]by[ -]\d|cc[ -]by$)", re.I)
BAD_TOKENS = {"sa", "nc", "nd"}                      # CC BY-SA / NC / ND (ShareAlike, NonCommercial, NoDerivatives)
MIN_W, MIN_H = 500, 400
MAX_PHOTOS = 4                                       # video başına en fazla bu kadar farklı arama
MAX_BYTES = 8 * 1024 * 1024
BUDGET_S = 75                                        # tüm aramalar için toplam süre sınırı (ağ takılırsa üretimi bekletme)
MIMES = ("image/jpeg", "image/png", "image/webp")
TIMEOUT = (8, 25)


# ---------------------------------------------------------------- lisans / görüntü denetimi
def strip_html(s, n=80):
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def short_author(s, n=45):
    """Uzun 'Artist' alanını kısalt: ilk ';' / ' - ' parçası, kelime sınırında kes."""
    s = re.split(r";| - |\n", strip_html(s, 300))[0].strip()
    if len(s) > n:
        s = s[:n].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return s


def license_ok(lic):
    """Kamu malı / CC0 / CC BY kabul; ShareAlike, NonCommercial, NoDerivatives, lisanssız ya da bilinmeyen reddedilir."""
    lic = (lic or "").strip()
    if not lic or not OK_LIC.match(lic):
        return False
    return not (set(re.split(r"[\s\-_/]+", lic.lower())) & BAD_TOKENS)


def image_info(data):
    """Başlıktan (ext, genişlik, yükseklik) okur; JPEG/PNG/WebP değilse ya da bozuksa None. Pillow gerekmez."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
            return "png", w, h
        if data[:3] == b"\xff\xd8\xff":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                m = data[i + 1]
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                    i += 2
                    continue
                n = struct.unpack(">H", data[i + 2:i + 4])[0]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return "jpg", w, h
                i += 2 + n
            return None
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            k = data[12:16]
            if k == b"VP8X":
                return "webp", 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
            if k == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return "webp", w & 0x3FFF, h & 0x3FFF
            if k == b"VP8L":
                b = int.from_bytes(data[21:25], "little")
                return "webp", (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- önbellek
def norm(q):
    return re.sub(r"\s+", " ", str(q or "").strip().lower())


def slug(q):
    """Aramadan kararlı dosya adı: aynı arama her zaman aynı dosya (yeniden indirme yok)."""
    q = norm(q)
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode()).strip("-")[:48] or "foto"
    return f"{base}-{hashlib.sha1(q.encode('utf-8')).hexdigest()[:8]}"


def cached(q):
    """Önbellekteki kayıt {file, license, author, page, ...} ya da None."""
    try:
        with open(os.path.join(DIR, slug(q) + ".json"), encoding="utf-8") as f:
            meta = json.load(f)
        return meta if os.path.isfile(os.path.join(DIR, meta["file"])) else None
    except Exception:
        return None


# ---------------------------------------------------------------- Commons
def find(query):
    """İlk uygun sonuç {url, license, author, page} ya da None (HTTP/JSON hataları fırlatır; resolve yakalar)."""
    r = requests.get(API, headers=UA, timeout=TIMEOUT, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 15, "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1280})
    r.raise_for_status()
    pages = sorted(((r.json().get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = strip_html((md.get("LicenseShortName") or {}).get("value", ""))
        if not license_ok(lic) or ii.get("mime") not in MIMES:
            continue
        if ii.get("width", 0) < MIN_W or ii.get("height", 0) < MIN_H:
            continue
        url = ii.get("thumburl") or ii.get("url")
        if not url:
            continue
        who = short_author((md.get("Artist") or {}).get("value", "")) or short_author((md.get("Credit") or {}).get("value", ""))
        return {"url": url, "license": lic, "author": who or "Wikimedia Commons", "page": ii.get("descriptionurl", "")}
    return None


# ---------------------------------------------------------------- NASA (ikinci kaynak, 11 Ara)
NASA_API = "https://images-api.nasa.gov"
NASA_ON = os.environ.get("FABRIKA_NASA", "1").strip().lower() not in ("0", "false", "no", "off")
# NASA kendi görüntüleri kamu malı; ama başkasının telif hakkı olan görselleri, tanınabilir kişiler ve logolar istisna (NASA görsel kullanım rehberi).
NASA_SKIP = re.compile(r"(©|copyright|courtesy|all rights reserved|getty|reuters|associated press|\bap photo|"
                       r"astronaut|portrait|crew|administrator|employee|ceremony|press conference|students?|visitors?|"
                       r"\blogo\b|insignia|meatball|patch)", re.I)
NASA_SIZES = ("~large.jpg", "~medium.jpg", "~orig.jpg")
# Yalnız uzay/gökyüzü aramaları NASA'ya gider: başka konularda NASA araması ilgisiz sonuç (ör. "shark" adlı uydu görüntüsü) getirebilir.
SPACE = re.compile(r"\b(space|planet\w*|mercury|venus|earth from|mars|martian|jupiter|saturn|uranus|neptune|pluto|moon|lunar|sun\b|solar|"
                   r"star\w*|galax\w*|nebula|black hole|comet|asteroid|meteor\w*|aurora|eclipse|orbit\w*|rocket|launch|spacecraft|"
                   r"satellite|rover|telescope|hubble|webb|jwst|cassini|voyager|juno|apollo|artemis|iss\b|space station|cosmos|universe|"
                   r"supernova|exoplanet|milky way|titan|europa|io\b|ganymede)", re.I)


def nasa_topic(query):
    return bool(SPACE.search(str(query or "")))


def nasa_ok(d):
    """NASA kaydı kullanılabilir mi: görsel, bir NASA merkezi kaynaklı, telif/kişi/logo işareti yok."""
    if d.get("media_type") != "image" or not d.get("nasa_id") or not d.get("center"):
        return False
    text = " ".join([str(d.get("title", "")), str(d.get("description", ""))[:1500], " ".join(map(str, d.get("keywords") or [])),
                     str(d.get("photographer", "")), str(d.get("secondary_creator", ""))])
    return not NASA_SKIP.search(text)


def nasa_find(query):
    """İlk uygun NASA görseli {url, license, author, page} ya da None (HTTP hataları fırlatır)."""
    r = requests.get(f"{NASA_API}/search", headers=UA, timeout=TIMEOUT, params={"q": query, "media_type": "image", "page_size": 20})
    r.raise_for_status()
    for it in ((r.json().get("collection") or {}).get("items") or [])[:20]:
        d = (it.get("data") or [{}])[0]
        if not nasa_ok(d):
            continue
        a = requests.get(f"{NASA_API}/asset/{d['nasa_id']}", headers=UA, timeout=TIMEOUT)
        a.raise_for_status()
        hrefs = [x.get("href", "") for x in ((a.json().get("collection") or {}).get("items") or [])]
        url = next((h for suf in NASA_SIZES for h in hrefs if h.lower().endswith(suf)), None)
        if url:
            return {"url": url.replace("http://", "https://", 1), "license": "Public domain (NASA)",
                    "author": f"NASA/{d['center']}", "page": f"https://images.nasa.gov/details/{d['nasa_id']}"}
    return None


def fetch_nasa(query):
    """Yalnız NASA'da ara + indir (test ve yedek için). Başarıda meta, aksi halde None. Asla fırlatmaz."""
    return fetch(query, sources=("nasa",))


def _find_any(query, sources):
    for src in sources:
        if src == "commons":
            hit = find(query)
            w = str(query).split()
            for n in (3, 2):                                      # 7 Ara: 5 kelimelik sorgular ("tall giraffe standing alert African") sonuç vermedi, sahneler boş kaldı
                if not hit and len(w) > n:
                    hit = find(" ".join(w[:n]))
                    if hit:
                        print(f"fotoğraf kısaltılmış sorguyla bulundu: {' '.join(w[:n])}")
        elif src == "nasa" and NASA_ON and nasa_topic(query):
            try:
                hit = nasa_find(query)
                if not hit and len(str(query).split()) > 3:
                    hit = nasa_find(" ".join(str(query).split()[:3]))
            except Exception as e:                                # NASA hatası Commons sonucunu ya da akışı bozmasın
                print(f"NASA arşivi yanıt vermedi ({query}): {type(e).__name__}")
                hit = None
            if hit:
                print(f"fotoğraf NASA arşivinden: {query}")
        else:
            hit = None
        if hit:
            return hit
    return None


def fetch(query, sources=("commons", "nasa")):
    """Ara (Commons, yoksa NASA) + indir + doğrula + önbelleğe yaz. Başarıda meta, aksi halde None. Asla fırlatmaz."""
    try:
        hit = _find_any(query, sources)
        if not hit:
            print(f"fotoğraf bulunamadı (lisans/boyut uygun sonuç yok): {query}")
            return None
        r = requests.get(hit["url"], headers=UA, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.content
        if len(data) > MAX_BYTES:
            raise ValueError("dosya çok büyük")
        info = image_info(data)
        if not info or info[1] < MIN_W or info[2] < MIN_H:
            print(f"fotoğraf atıldı (bozuk/küçük görüntü): {query}")
            return None
        os.makedirs(DIR, exist_ok=True)
        name = f"{slug(query)}.{info[0]}"
        with open(os.path.join(DIR, name), "wb") as f:
            f.write(data)
        meta = {"query": norm(query), "file": name, "license": hit["license"], "author": hit["author"], "page": hit["page"],
                "w": info[1], "h": info[2]}
        with open(os.path.join(DIR, slug(query) + ".json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)
        return meta
    except Exception as e:
        print(f"fotoğraf alınamadı ({query}): {type(e).__name__}: {str(e)[:100]}")
        return None


# ---------------------------------------------------------------- spec yardımcıları
def queries(spec):
    """Spec'teki tüm fotoğraf aramaları (sıralı, tekrarsız): bg_photo, s3d nesneleri, diagram elemanları."""
    out = []
    for sc in (spec or {}).get("scenes", []):
        for q in [sc.get("bg_photo")] + [o.get("search") for o in (sc.get("objects") or []) + (sc.get("elements") or []) if o.get("k") == "photo"]:
            if isinstance(q, str) and q.strip() and q not in out:
                out.append(q)
    return out


def photo_map(spec):
    """{spec'teki arama: './_photos/dosya'} yalnızca önbellekte hazır olanlar için. Diskten okur, ağ yok; hata -> boş."""
    try:
        m = {}
        for q in queries(spec)[:MAX_PHOTOS]:
            meta = cached(q)
            if meta:
                m[q] = "./_photos/" + meta["file"]
        return m
    except Exception as e:
        print(f"fotoğraf haritası okunamadı: {type(e).__name__}")
        return {}


def credit_line(meta):
    return f"{meta['author']} ({meta['license']}) {meta['page']}".strip()


def credit_lines(spec):
    seen = []
    for q in queries(spec)[:MAX_PHOTOS]:
        meta = cached(q)
        if meta:
            line = credit_line(meta)
            if line not in seen:
                seen.append(line)
    return seen


def credits_block(lines, lang="tr"):
    if not lines:
        return ""
    src = "Wikimedia Commons, NASA" if any("images.nasa.gov" in l for l in lines) else "Wikimedia Commons"
    if all("images.nasa.gov" in l for l in lines):
        src = "NASA"
    return (f"Images ({src}):" if lang == "en" else f"Görseller ({src}):") + "".join(f"\n• {l}" for l in lines)


_BLOCK = re.compile(r"\n*(Görseller|Images) \((Wikimedia Commons|NASA)[^)]*\):.*\Z", re.S)


def apply_credits(idea, lines, lang="tr"):
    """idea["caption"] sonuna kompakt 'Görseller' bloğu ekler (varsa eskisini değiştirir); idea["photo_credits"] kaydeder."""
    cap = _BLOCK.sub("", str(idea.get("caption", "") or "")).rstrip()
    block = credits_block(lines, lang)
    idea["caption"] = (cap + "\n\n" + block) if block and cap else (block or cap)
    idea["photo_credits"] = list(lines)
    return idea["caption"]


# ---------------------------------------------------------------- otomatik öneri
# Muhafazakâr: yalnızca bilinen somut konular (ASCII'ye katlanmış Türkçe/İngilizce kök -> somut İngilizce Commons araması).
TOPICS = [
    ("kara delik", "M87 black hole Event Horizon Telescope"), ("black hole", "M87 black hole Event Horizon Telescope"),
    ("venus", "Venus planet Magellan radar"), ("mars", "Mars surface Curiosity rover"), ("jupiter", "Jupiter Juno spacecraft image"),
    ("saturn", "Saturn Cassini image rings"), ("neptun", "Neptune Voyager 2 image"),
    ("gunes", "Sun Solar Dynamics Observatory"),
    # 11 Ara: tek başına "dünya" (= world) ve "earth" (earthquake de eşleşiyordu) Kazan, çöl, buzul gibi ilgisiz videolara
    # Apollo 17 Dünya fotoğrafı ekliyordu; yalnız gezegen olarak Dünya kastedildiğinde eşleşsin.
    ("dunya gezegen", "Blue Marble Earth Apollo 17"), ("gezegenimiz", "Blue Marble Earth Apollo 17"),
    ("dunya uzaydan", "Blue Marble Earth Apollo 17"), ("planet earth", "Blue Marble Earth Apollo 17"),
    ("piramit", "Great Pyramid of Giza"), ("pyramid", "Great Pyramid of Giza"), ("antikythera", "Antikythera mechanism"),
    ("kopekbaligi", "great white shark"), ("shark", "great white shark"), ("balina", "humpback whale"), ("whale", "humpback whale"),
    ("ahtapot", "octopus underwater"), ("octopus", "octopus underwater"), ("mariana", "Mariana Trench Challenger Deep NOAA"),
    ("volkan", "volcano eruption lava"), ("volcano", "volcano eruption lava"), ("simsek", "lightning storm"), ("lightning", "lightning storm"),
    ("balast", "railway track ballast"), ("ballast", "railway track ballast"), ("lokomotif", "steam locomotive"), ("locomotive", "steam locomotive"),
    ("hizli tren", "high-speed train"), ("tren", "passenger train railway"),
]
TR_ONLY = set("çğıöşüÇĞİÖŞÜ")
STOP = {"the", "and", "for", "with", "neden", "nasil", "peki", "bunu", "biliyor", "muydun"}


def _fold(s):
    s = str(s or "").lower().replace("ı", "i")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def suggest_search(title="", lines=(), claims=()):
    """Başlık / kanca satırları / iddialardan 1 somut İngilizce arama türetir; emin değilse ''. Ağ yok."""
    texts = [" ".join([str(title)] + [re.sub(r"\*", "", str(l)) for l in lines]), " ".join(str(c) for c in claims)]
    for t in texts:
        f = " " + _fold(t) + " "
        for key, q in TOPICS:
            if re.search(r"\b" + re.escape(key) + r"[a-z]{0,5}\b", f):
                return q
    words = re.sub(r"\*", "", str(title) + " " + " ".join(str(l) for l in lines)).split()      # açık özel adlar: Apollo 17, Marmaray...
    cand = []
    for i, w in enumerate(words):
        w2 = w.strip(".,!?:;\"'()")
        if i and len(w2) >= 4 and w2[:1].isupper() and not (set(w2) & TR_ONLY) and "'" not in w and w2.lower() not in STOP and w2.isalnum():
            cand.append(w2)
            if i + 1 < len(words) and words[i + 1].strip(".,!?:;").isdigit():
                cand.append(words[i + 1].strip(".,!?:;"))
            break
    return " ".join(cand)


def add_suggestion(spec, title="", claims=()):
    """Spec'te HİÇ fotoğraf araması yoksa: kancaya (3D arka planı yoksa) ya da ilk diagram'a bg_photo ekler. Eklenen aramayı döndürür."""
    if queries(spec):
        return None
    scs = spec.get("scenes", [])
    hook = next((s for s in scs if s.get("type") == "hook"), None)
    q = suggest_search(title, (hook or {}).get("lines", []), claims)
    if not q:
        return None
    target = next((s for s in scs if s.get("type") == "hook" and not s.get("objects")), None) or next((s for s in scs if s.get("type") == "diagram"), None)
    if not target:
        return None
    target["bg_photo"] = q
    return q


def enabled(ch=None):
    if os.environ.get("FABRIKA_PHOTOS", "").strip().lower() in ("0", "false", "off", "no"):
        return False
    return bool(((ch or {}).get("video") or {}).get("photos", True))


def resolve(spec, title="", claims=(), suggest=False, ch=None, fetcher=None):
    """Spec'teki aramaları önbelleğe indirir (yoksa); bulunamayanlar sessizce atlanır. Kaynak satırlarını döndürür.
    FAIL-OPEN: ne olursa olsun fırlatmaz; hata -> mevcut önbellekle devam."""
    try:
        if not enabled(ch):
            return []
        if suggest:
            q = add_suggestion(spec, title, claims)
            if q:
                print(f"otomatik fotoğraf önerisi: {q}")
        t0, get = time.monotonic(), (fetcher or fetch)
        for q in queries(spec)[:MAX_PHOTOS]:
            if cached(q):
                continue
            if time.monotonic() - t0 > BUDGET_S:
                print("fotoğraf süre sınırı doldu; kalanlar çizimle devam ediyor")
                break
            get(q)
        return credit_lines(spec)
    except Exception as e:
        print(f"fotoğraf adımı atlandı ({type(e).__name__}: {str(e)[:100]})")
        return []
