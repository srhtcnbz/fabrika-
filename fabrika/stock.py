"""Gerçek stok video sahneleri (Pexels + Pixabay, ücretsiz; anahtarlar: PEXELS_KEY, PIXABAY_KEY). 8 Ara 2026: belgesel tarzı için yapay zekâ görselleri yetmedi
(dinozor sahnesinde dinozor yok, tutulma tutulmaya benzemiyor). Sahnede "stock": "2-4 İngilizce kelime" varsa önce gerçek video aranır;
bulunursa kareler çıkarılır (1080x1920, 30 fps; geri alma: FABRIKA_STOCK_RES=720x1280, FABRIKA_STOCK_Q=4) ve motor sahneyi videoyla oynatır.
Bulunamazsa sahne "prompt" ile görsele döner. Pexels ve Pixabay lisansları ticari kullanıma izin verir, atıf zorunlu değil; yine de açıklamaya kısa kaynak satırı eklenir."""
import hashlib
import json
import os
import subprocess

import requests

from .photos import DIR

KEY = os.environ.get("PEXELS_KEY", "")
PIXABAY_KEY = os.environ.get("PIXABAY_KEY", "")
API = "https://api.pexels.com/videos/search"
PIXABAY_API = "https://pixabay.com/api/videos/"
FPS = 30
W, H = 1080, 1920
MAX_SEC = 9.0


def _res():
    """Kare çözünürlüğü (varsayılan 1080x1920; geri alma: FABRIKA_STOCK_RES=720x1280)."""
    raw = os.environ.get("FABRIKA_STOCK_RES", "").lower().strip()
    if "x" in raw:
        try:
            w, h = (int(p) for p in raw.split("x", 1))
            if 360 <= w <= 2160 and 640 <= h <= 3840:
                return w, h
        except ValueError:
            pass
    return W, H


def _quality():
    """JPEG sıkıştırma kalitesi (-q:v, düşük = daha keskin; varsayılan 2, eski 4: FABRIKA_STOCK_Q=4)."""
    try:
        q = int(os.environ.get("FABRIKA_STOCK_Q", "2"))
        return max(1, min(31, q))
    except ValueError:
        return 2


def _cands_n():
    """Sahne başına aday video sayısı (varsayılan 6, eski 4: FABRIKA_STOCK_CANDS=4)."""
    try:
        n = int(os.environ.get("FABRIKA_STOCK_CANDS", "6"))
        return max(1, min(10, n))
    except ValueError:
        return 6


YATAY_MIN_H = 1440      # yatay çekimin ortası dikeye kırpılır: 2160 satırda tam çözünürlük, 1440'ta hafif büyütme; 1080 yumuşak kalır


def _yatay_n():
    """Dikey adayların yanına eklenen yatay (4K/2K, ortadan kırpılan) aday sayısı (varsayılan 3, kapatma: FABRIKA_STOCK_YATAY=0)."""
    try:
        return max(0, min(6, int(os.environ.get("FABRIKA_STOCK_YATAY", "3"))))
    except ValueError:
        return 3


def available():
    return bool(KEY or PIXABAY_KEY)


def _ffmpeg():
    from .publish_yt import _ffmpeg as f
    return f()


def _file(v):
    """Videonun en uygun dosyası: dikey, en az 1280 yükseklik; 1080x1920'ye en yakını."""
    best, score = None, None
    for f in v.get("video_files") or []:
        w, h = int(f.get("width") or 0), int(f.get("height") or 0)
        if f.get("file_type") != "video/mp4" or h < 1280 or h <= w:
            continue
        s = abs(h - 1920) + (0 if abs(w / h - 9 / 16) < .02 else 400)
        if score is None or s < score:
            best, score = f, s
    return best


def _file_yatay(v):
    """24 Ara: yatay videonun 2160 satıra en yakın dosyası (en az YATAY_MIN_H). Dikeyde bulunmayan uzay, doğa, bilim çekimleri için."""
    fs = [f for f in v.get("video_files") or [] if f.get("file_type") == "video/mp4"
          and int(f.get("width") or 0) > int(f.get("height") or 0) >= YATAY_MIN_H]
    return min(fs, key=lambda f: abs(int(f["height"]) - 2160), default=None)


def candidates(videos, need, n=None, exclude=None, sec=None):
    """Sahne süresine yeten, dikey (sec=_file_yatay ise yatay) dosyası olan ilk n video: [(video, dosya), ...] (alaka sırası korunur)."""
    n = _cands_n() if n is None else n
    ban = {str(x) for x in (exclude or ()) if x}
    out = []
    for v in videos or []:
        vid = str(v.get("id") or "")
        if vid and vid in ban:
            continue
        f = (sec or _file)(v) if float(v.get("duration") or 0) >= need else None
        if f:
            out.append((v, f))
        if len(out) >= n:
            break
    return out


def pick(videos, need):
    c = candidates(videos, need, 1)
    return c[0] if c else None


def _pixabay_norm(hit):
    """Pixabay video kaydını Pexels yapısına dönüştürür."""
    vids = hit.get("videos") or {}
    files, thumb = [], ""
    for k in ("large", "medium", "small", "tiny"):
        item = vids.get(k) or {}
        if item.get("url"):
            files.append({
                "file_type": "video/mp4",
                "width": int(item.get("width") or 0),
                "height": int(item.get("height") or 0),
                "link": item["url"],
            })
        if not thumb and item.get("thumbnail"):
            thumb = item["thumbnail"]
    return {
        "id": f"pixabay:{hit.get('id', '')}",
        "source": "pixabay",
        "duration": hit.get("duration") or 0,
        "url": hit.get("pageURL") or "",
        "user": {"name": hit.get("user") or "Pixabay"},
        "image": thumb,
        "video_files": files,
    }


def _thumb_url(v):
    """Seçici için önizleme karesi: Pexels'te ilk kare yerine klibin ortasındaki kare (açılış kararmasını atlar)."""
    pics = v.get("video_pictures") or []
    if pics:
        mid = pics[len(pics) // 2]
        if isinstance(mid, dict) and mid.get("picture"):
            return mid["picture"]
    return v.get("image") or ""


def by_id(vid, need, src="pexels"):
    """'pexels:<id>' ya da 'pixabay:<id>' ile elle seçilmiş video (10 Ara: yer adı geçen sahnelerde arama başka şehri getiriyordu)."""
    if src == "pixabay":
        r = requests.get(PIXABAY_API, timeout=60, params={"key": PIXABAY_KEY, "id": vid})
        r.raise_for_status()
        hits = [_pixabay_norm(h) for h in (r.json().get("hits") or [])]
        return candidates(hits, 0, 1) or candidates(hits, 0, 1, sec=_file_yatay)
    r = requests.get(f"https://api.pexels.com/videos/videos/{vid}", headers={"Authorization": KEY}, timeout=60)
    r.raise_for_status()
    return candidates([r.json()], 0, 1) or candidates([r.json()], 0, 1, sec=_file_yatay)     # ikiz videonun çekimi yatay olabilir


def _search_pexels(query, need, n, exclude=None, yatay=False):
    r = requests.get(API, headers={"Authorization": KEY}, timeout=60,
                     params={"query": query, "orientation": "landscape" if yatay else "portrait", "size": "large" if yatay else "medium", "per_page": 20})
    r.raise_for_status()
    return candidates(r.json().get("videos"), need, n, exclude=exclude, sec=_file_yatay if yatay else None)


def search_pixabay(query, need, n=None, exclude=None, yatay=False):
    """Pixabay Video API araması (PIXABAY_KEY gerekir)."""
    if not PIXABAY_KEY:
        return []
    n = _cands_n() if n is None else n
    r = requests.get(PIXABAY_API, timeout=60,
                     params={"key": PIXABAY_KEY, "q": query, "safesearch": "true", "per_page": 20})
    r.raise_for_status()
    hits = [_pixabay_norm(h) for h in (r.json().get("hits") or [])]
    return candidates(hits, need, n, exclude=exclude, sec=_file_yatay if yatay else None)


def search(query, need, n=None, exclude=None):
    """Önce dikey adaylar, sonra birkaç yatay 4K aday (dikey arşiv dar: 24 Ara'da "astronaut spacewalk earth" hiç bulunamadı)."""
    out = _search_dikey(query, need, n, exclude)
    m = _yatay_n() if n is None or n > 1 or not out else 0
    if not m or query.startswith(("pexels:", "pixabay:")):
        return out
    ids = {str(v.get("id")) for v, _ in out}
    px, pb = [], []
    for ad, var, fn in (("pexels", KEY, _search_pexels), ("pixabay", PIXABAY_KEY, search_pixabay)):
        if var:
            try:
                got = fn(query, need, m, exclude=exclude, yatay=True)
                px, pb = (got, pb) if ad == "pexels" else (px, got)
            except Exception as e:
                print(f"yatay stok aranamadı ({ad}, {query}): {type(e).__name__}")
    sira = [x for i in range(m) for x in px[i:i + 1] + pb[i:i + 1]]
    return out + [x for x in sira if str(x[0].get("id")) not in ids][:m]


def _search_dikey(query, need, n=None, exclude=None):
    n = _cands_n() if n is None else n
    kw = {"exclude": exclude} if exclude else {}
    if query.startswith("pexels:"):
        return by_id(query.split(":", 1)[1].strip(), need, "pexels")
    if query.startswith("pixabay:"):
        return by_id(query.split(":", 1)[1].strip(), need, "pixabay")
    if KEY and not PIXABAY_KEY:
        return _search_pexels(query, need, n, **kw)
    if PIXABAY_KEY and not KEY:
        return search_pixabay(query, need, n, **kw)
    px, pb = [], []
    err = None
    try:
        px = _search_pexels(query, need, n, **kw)
    except Exception as e:
        err = e
    try:
        pb = search_pixabay(query, need, n, **kw)
    except Exception as e:
        if err is not None:
            raise err
    if not px and not pb and err is not None:
        raise err
    # İki havuzu sırayla harmanla: seçici hem Pexels hem Pixabay adaylarını birlikte görsün
    merged = []
    for i in range(max(len(px), len(pb))):
        if i < len(px):
            merged.append(px[i])
        if len(merged) >= n:
            break
        if i < len(pb):
            merged.append(pb[i])
        if len(merged) >= n:
            break
    return merged


CHOOSER = """Bir belgesel videosu için stok görüntü seçiyorsun. {img} dosyasını Read aracıyla aç: her SATIR bir sahne, her sütun o sahne için
bir aday videonun karesi; karelerin üstünde "S<sahne>-<aday>" etiketi var. Her sahnede seslendirmede söylenen şeyi GERÇEKTEN gösteren,
konusu kadrajda büyük ve net olan, sinematik (güzel ışık, temiz kompozisyon) adayı seç. Anlatılanı göstermeyen (ör. "lazer" denirken lazer
olmayan, "fosil" denirken taze deniz kabuğu, "tam tutulma" denirken kısmi tutulma) ya da yazı/logo/filigran içeren aday SEÇME.
YER: sahnede bir şehir/yapı/ülke adı geçiyorsa görüntü O YER olmalı; başka bir yer olduğu anlaşılan adayı (ör. Kazan denirken Moskova
Kızıl Meydanı, Tatarstan denirken İstanbul Boğazı) kesinlikle seçme; emin değilsen yer belli etmeyen genel bir adayı seç ya da 0 ver.
DÖNEM: geçmişi anlatan sahnede araba, reklam panosu, modern bina gibi çağ dışı öğe baskın olan adayı seçme.
Hiçbiri uymuyorsa o sahne için 0 yaz ve "yeni" içinde o sahne için stok arşivde BULUNABİLECEK daha genel ama yine anlatıyı gösteren
2-4 kelimelik İngilizce bir arama ver (ör. "bright fireball meteor" yerine "meteor shower night sky", "car crash" yerine "car headlights rain night").
Sahneler:
{rows}
Sadece JSON döndür: {{"secim": [her sahne için aday numarası 1-{n} ya da 0, sahne sırasıyla], "yeni": {{"<0 verilen sahne no>": "yeni arama"}}}}"""


def _sheet(rows, path, tw=240, th=427):
    """rows: [[resim yolu, ...], ...] -> numaralı ızgara (satır = sahne)."""
    from PIL import Image, ImageDraw, ImageOps
    cols = max(len(r) for r in rows)
    sheet = Image.new("RGB", (cols * tw, len(rows) * (th + 30)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        for c, img in enumerate(row):
            x, y = c * tw, r * (th + 30)
            try:
                im = Image.open(img).convert("RGB")
                sheet.paste(ImageOps.fit(im, (tw, th)), (x, y + 30))      # videodaki gibi ortadan 9:16 kırp: yatay adayın gerçek kadrajı görünsün
            except Exception:
                pass
            d.text((x + 8, y + 8), f"S{r + 1}-{c + 1}", fill=(255, 220, 120))
    sheet.save(path, quality=80)
    return path


def choose(items, ask, rescue=None):
    """items: [(sahne, [(video, dosya), ...]), ...] -> her sahne için seçilen aday indeksi (0 tabanlı) ya da None (hiçbiri uymuyor).
    Yapay zekâ karelere bakıp seçer (8 Ara: ilk sonuç çoğu zaman anlatıyı göstermiyordu); bakamazsa ilk aday.
    Elle seçilmiş ('pexels:<id>', 'pixabay:<id>') sahneler seçiciye gitmez."""
    first = [0 if c else None for _, c in items]
    fixed = [str(sc.get("stock", "")).startswith(("pexels:", "pixabay:")) for sc, _ in items]
    if any(fixed):
        rest = [(i, it) for i, it in enumerate(items) if not fixed[i]]
        sub_rescue = {} if rescue is not None else None
        got = choose([it for _, it in rest], ask, sub_rescue) if rest else []
        for (i, _), g in zip(rest, got):
            first[i] = g
        for k, v in (sub_rescue or {}).items():
            rescue[rest[k][0]] = v
        return first
    if not ask or not any(len(c) > 1 for _, c in items):
        return first
    try:
        tmp = os.path.join(DIR, "_aday")
        os.makedirs(tmp, exist_ok=True)
        rows = []
        for r, (_, cands) in enumerate(items):
            row = []
            for c, (v, _) in enumerate(cands):
                p = os.path.join(tmp, f"{r}_{c}.jpg")
                with requests.get(_thumb_url(v), timeout=60) as resp:
                    resp.raise_for_status()
                    open(p, "wb").write(resp.content)
                row.append(p)
            rows.append(row)
        sheet = _sheet(rows, os.path.abspath("_stok_aday.jpg"))      # çalışma klasöründe: Claude Read izni
        desc = "\n".join(f"S{i + 1}: söylenen: {sc.get('say') or ' '.join(sc.get('lines') or []) or sc.get('text', '')} | aranan: {sc.get('stock')}"
                          for i, (sc, _) in enumerate(items))
        raw = ask(CHOOSER.format(img=sheet, rows=desc, n=max(len(c) for _, c in items)), image=sheet)
        res = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        sel = res["secim"]
        if rescue is not None:
            for k, q in (res.get("yeni") or {}).items():
                q = str(q).strip()
                if str(k).isdigit() and 1 <= int(k) <= len(items) and 3 <= len(q) <= 60:
                    rescue[int(k) - 1] = q
        out = []
        for (_, cands), s in zip(items, list(sel) + [1] * len(items)):
            s = int(s)
            out.append(s - 1 if 1 <= s <= len(cands) else None)
        print("stok seçimi (yapay zekâ):", [None if o is None else o + 1 for o in out])
        return out
    except Exception as e:
        print(f"stok seçimi yapılamadı, ilk adaylar kullanılıyor ({type(e).__name__}: {str(e)[:120]})")
        return first


def extract_frames_from_file(src_path, key, need, start=0.0, max_dur=None):
    """Yerel mp4 dosyasından 1080x1920 (FABRIKA_STOCK_RES) 30 fps JPEG kareleri çıkarır; ./_photos/v_<key>/... listesi döner."""
    w, h = _res()
    q = _quality()
    out = os.path.join(DIR, f"v_{key}")
    os.makedirs(out, exist_ok=True)
    dur = min(MAX_SEC, max(need + 1.5, 4.0), float(max_dur or MAX_SEC))
    cmd = [_ffmpeg(), "-y", "-v", "error"]
    if start > 0:
        cmd += ["-ss", f"{start:.2f}"]
    cmd += ["-t", f"{dur:.2f}", "-i", src_path,
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS}", "-q:v", str(q),
            os.path.join(out, "%04d.jpg")]
    subprocess.run(cmd, check=True)
    names = sorted(n for n in os.listdir(out) if n.endswith(".jpg"))
    if len(names) < FPS:
        return None
    return [f"./_photos/v_{key}/{n}" for n in names]


def frames_for(query, need, hit=None):
    """query -> (kare yolları listesi, kaynak satırı) ya da None. Kareler önbellekte varsa yeniden indirilmez."""
    w, h = _res()
    q = _quality()
    vid = (hit[0].get("id") if hit else "") or ""
    key = hashlib.md5(f"{query}|{round(need, 1)}|{vid}|{w}x{h}|q{q}".encode()).hexdigest()[:10]
    out = os.path.join(DIR, f"v_{key}")
    meta = os.path.join(out, "meta.json")
    if os.path.isfile(meta):
        m = json.load(open(meta, encoding="utf-8"))
        return m["frames"], m["credit"]
    if hit is None:
        c = search(query, need, 1)
        hit = c[0] if c else None
    if not hit:
        print(f"stok video bulunamadı: {query}")
        return None
    v, f = hit
    os.makedirs(out, exist_ok=True)
    src = os.path.join(out, "src.mp4")
    with requests.get(f["link"], stream=True, timeout=180) as r:
        r.raise_for_status()
        with open(src, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
    dur = min(MAX_SEC, max(need + 1.5, 4.0), float(v.get("duration") or MAX_SEC))
    start = max(0.0, min(1.0, float(v.get("duration") or 0) - dur))     # ilk saniye çoğu klipte durgun/kararma: varsa atla
    frames = extract_frames_from_file(src, key, need, start=start, max_dur=v.get("duration") or MAX_SEC)
    os.remove(src)
    if not frames:
        print(f"stok video çok kısa çıktı: {query}")
        return None
    src_name = "Pixabay" if (v.get("source") == "pixabay" or str(v.get("id", "")).startswith("pixabay:")) else "Pexels"
    credit = f"Video: {(v.get('user') or {}).get('name', src_name)} / {src_name}"
    json.dump({"frames": frames, "credit": credit, "query": query, "page": v.get("url")}, open(meta, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"stok video: {query} -> {len(frames)} kare ({w}x{h}, {credit})")
    return frames, credit


def resolve(spec, ask=None, exclude=None):
    """Sahnelerdeki "stock" sorgularını gerçek videoyla doldur. ask verilirse adaylar arasından yapay zekâ seçer.
    exclude: daha önce öz denetimde reddedilen video kimlikleri (aynı klip tekrar seçilmez).
    Dönen: kaynak satırları (açıklamaya eklenir)."""
    if not available():
        if any(sc.get("stock") for sc in spec.get("scenes", [])):
            print("stok video atlandı: PEXELS_KEY/PIXABAY_KEY yok (sahneler görselle üretilecek)")
        return []
    ban = {str(x) for x in (exclude or ()) if x}
    ban.update(str(sc.get("_stock_id")) for sc in spec.get("scenes", []) if sc.get("_stock_id") and sc.get("frames"))
    todo = []
    for sc in spec.get("scenes", []):
        q = str(sc.get("stock") or "").strip()
        if not q or sc.get("frames") or sc.get("type") not in ("illus", "hook", "outro"):
            continue
        try:
            cands = search(q, float(sc.get("dur", 4)), exclude=ban) if ban else search(q, float(sc.get("dur", 4)))
            todo.append((sc, cands))
        except Exception as e:
            print(f"stok video aranamadı ({q}): {type(e).__name__}: {str(e)[:120]}")
    rescue = {}
    picks = choose(todo, ask, rescue)
    # 10 Ara: uymayan sahne yapay görsele düşünce gerçek çekim ile yapay kare karışıyordu; bir kez daha genel bir aramayla dene
    redo = [i for i, k in enumerate(picks) if k is None and i in rescue]
    if redo:
        again = []
        for i in redo:
            sc = todo[i][0]
            try:
                cands = search(rescue[i], float(sc.get("dur", 4)), exclude=ban) if ban else search(rescue[i], float(sc.get("dur", 4)))
                again.append((sc, cands))
            except Exception as e:
                print(f"stok video aranamadı ({rescue[i]}): {type(e).__name__}")
                again.append((sc, []))
        for i, (sc, cands), k in zip(redo, again, choose(again, ask)):
            if k is not None:
                print(f"stok kurtarıldı: {sc['stock']} -> {rescue[i]}")
                sc["stock"] = rescue[i]
                todo[i], picks[i] = (sc, cands), k
    credits = []
    for (sc, cands), k in zip(todo, picks):
        q = sc["stock"]
        if k is None:
            if cands:
                print(f"stok video uygun değil, görsele dönülüyor: {q}")
            continue
        try:
            got = frames_for(q, float(sc.get("dur", 4)), cands[k])
        except Exception as e:
            print(f"stok video alınamadı ({q}): {type(e).__name__}: {str(e)[:120]}")
            got = None
        if not got:
            continue
        sc["frames"], sc["fps_v"], sc["_credit"] = got[0], FPS, got[1]
        vid = str(cands[k][0].get("id") or "")
        if vid:
            sc["_stock_id"] = vid
            ban.add(vid)
        if sc["type"] == "illus":
            sc["src"] = got[0][0]
        else:
            sc["bg_src"] = got[0][0]
        if got[1] not in credits:
            credits.append(got[1])
    return credits
