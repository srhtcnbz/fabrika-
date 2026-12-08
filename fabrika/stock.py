"""Gerçek stok video sahneleri (Pexels, ücretsiz; anahtar: PEXELS_KEY). 8 Ara 2026: belgesel tarzı için yapay zekâ görselleri yetmedi
(dinozor sahnesinde dinozor yok, tutulma tutulmaya benzemiyor). Sahnede "stock": "2-4 İngilizce kelime" varsa önce gerçek video aranır;
bulunursa kareler çıkarılır (720x1280, 30 fps) ve motor sahneyi videoyla oynatır. Bulunamazsa sahne "prompt" ile görsele döner.
Pexels lisansı ticari kullanıma izin verir, atıf zorunlu değil; yine de açıklamaya kısa kaynak satırı eklenir."""
import hashlib
import json
import os
import subprocess

import requests

from .photos import DIR

KEY = os.environ.get("PEXELS_KEY", "")
API = "https://api.pexels.com/videos/search"
FPS = 30
W, H = 720, 1280
MAX_SEC = 9.0


def available():
    return bool(KEY)


def _ffmpeg():
    from .publish_yt import _ffmpeg as f
    return f()


def pick(videos, need):
    """Arama sonucundan en uygun video dosyası: dikey, en az 1280 yükseklik, sahne süresine yeten; 1080x1920'ye en yakını."""
    best, score = None, None
    for v in videos or []:
        if float(v.get("duration") or 0) < need:
            continue
        for f in v.get("video_files") or []:
            w, h = int(f.get("width") or 0), int(f.get("height") or 0)
            if f.get("file_type") != "video/mp4" or h < 1280 or h <= w:
                continue
            s = abs(h - 1920) + (0 if abs(w / h - 9 / 16) < .02 else 400)
            if score is None or s < score:
                best, score = (v, f), s
    return best


def search(query, need):
    r = requests.get(API, headers={"Authorization": KEY}, timeout=60,
                     params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 15})
    r.raise_for_status()
    return pick(r.json().get("videos"), need)


def frames_for(query, need):
    """query -> (kare yolları listesi, kaynak satırı) ya da None. Kareler önbellekte varsa yeniden indirilmez."""
    key = hashlib.md5(f"{query}|{round(need, 1)}".encode()).hexdigest()[:10]
    out = os.path.join(DIR, f"v_{key}")
    meta = os.path.join(out, "meta.json")
    if os.path.isfile(meta):
        m = json.load(open(meta, encoding="utf-8"))
        return m["frames"], m["credit"]
    hit = search(query, need)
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
    subprocess.run([_ffmpeg(), "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", src,
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}", "-q:v", "4",
                    os.path.join(out, "%04d.jpg")], check=True)
    os.remove(src)
    names = sorted(n for n in os.listdir(out) if n.endswith(".jpg"))
    if len(names) < FPS:
        print(f"stok video çok kısa çıktı: {query}")
        return None
    frames = [f"./_photos/v_{key}/{n}" for n in names]
    credit = f"Video: {(v.get('user') or {}).get('name', 'Pexels')} / Pexels"
    json.dump({"frames": frames, "credit": credit, "query": query, "page": v.get("url")}, open(meta, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"stok video: {query} -> {len(frames)} kare ({credit})")
    return frames, credit


def resolve(spec):
    """Sahnelerdeki "stock" sorgularını gerçek videoyla doldur. Dönen: kaynak satırları (açıklamaya eklenir)."""
    if not available():
        if any(sc.get("stock") for sc in spec.get("scenes", [])):
            print("stok video atlandı: PEXELS_KEY yok (sahneler görselle üretilecek)")
        return []
    credits = []
    for sc in spec.get("scenes", []):
        q = str(sc.get("stock") or "").strip()
        if not q or sc.get("frames") or sc.get("type") not in ("illus", "hook", "outro"):
            continue
        try:
            got = frames_for(q, float(sc.get("dur", 4)))
        except Exception as e:
            print(f"stok video alınamadı ({q}): {type(e).__name__}: {str(e)[:120]}")
            got = None
        if not got:
            continue
        sc["frames"], sc["fps_v"] = got[0], FPS
        if sc["type"] == "illus":
            sc["src"] = got[0][0]
        else:
            sc["bg_src"] = got[0][0]
        if got[1] not in credits:
            credits.append(got[1])
    return credits
