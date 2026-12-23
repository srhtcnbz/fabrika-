"""Sahne illüstrasyonu üretimi: Cloudflare Workers AI, FLUX.1 schnell (ücretsiz günlük kota, kart yok).
Gizli anahtarlar: CF_ACCOUNT_ID, CF_API_TOKEN. Test: python -m fabrika.imggen (Telegram'a örnek görsel atar)."""
import base64
import os
import requests

CF_ACC, CF_TOK = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", "")
# 11 Ara: FLUX.1 schnell kare (1024x1024) veriyordu; dikey videoda ortası kırpılıp ~576x1024 büyütülüyordu (bulanık).
# FLUX.2 klein 4B aynı ücretsiz kotada gerçek 9:16 ve daha ayrıntılı görsel üretir. Eski yol: FABRIKA_CF_IMG_MODEL=@cf/black-forest-labs/flux-1-schnell
CF_FLUX1 = "@cf/black-forest-labs/flux-1-schnell"
CF_MODEL = os.environ.get("FABRIKA_CF_IMG_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
CF_SIZE = (864, 1536)   # 2x3 karo (512 px) = 768x1344 ile aynı nöron maliyeti, daha keskin
STYLE = ("cinematic photorealistic still, natural light, shallow depth of field, highly detailed, vertical 9:16 composition, "
         "the main subject clearly recognizable and centered in the upper two thirds, "
         "the whole subject fully inside the frame with clear margin on every side, never cut off by the frame edge")   # 1-2 Ara öz denetim: koşucu/kuş kadraj kenarında kesiliyordu
NEG = "absolutely no text, no letters, no numbers, no writing, no signs, no captions, no watermark, no logos, no symbols"


BRANDS = r"(?i)\b(national geographic|nat ?geo|bbc( earth)?|discovery channel|getty images?|shutterstock|reuters|nike|adidas|fifa|nba|olympics?)\b"


def clean(prompt):
    """Marka/yayın adlarını tariften çıkar: model bunları görsele logo olarak basıyor (5 Ara: 'NATIONAL GEOGRAPHIC' yazılı havuz)."""
    import re
    return re.sub(r"\s{2,}", " ", re.sub(BRANDS, "", prompt)).strip(" ,")


def available():
    return bool(CF_ACC and CF_TOK)


CF_DEAD = [False]
_CF_DEAD_AT = [0.0]
# 23 Ara: "daily free allocation" 429'u geçici çıkıyor. 22 Ara'da 33 görselden sonra geldi (11:03 UTC), 30 dk sonraki çalışmadan itibaren
# aynı gün 42 görsel daha Cloudflare'den üretildi; 15-22 Ara'da her gün tek videoyu vurdu ve o videonun bütün görselleri Pollinations'a düştü.
# Bu yüzden kota hatasından CF_RETRY_S saniye sonra Cloudflare yeniden yoklanır. 0 = eski yol (çalışma boyunca bir daha deneme).
CF_RETRY_S = int(os.environ.get("FABRIKA_CF_RETRY_S", "120") or 0)
_LAST_POLL = [0.0]
POLL = os.environ.get("FABRIKA_POLLINATIONS", "1") not in ("0", "false", "no")


def slow():
    """Görsel üretimi yavaş yolda mı: Cloudflare yok/kota bitti, yalnız Pollinations (IP başına ~47 sn/görsel)."""
    return POLL and (not available() or CF_DEAD[0])


def cf_retry_due(now=None):
    """Kota hatasından sonra Cloudflare'i yeniden yoklama zamanı geldi mi."""
    import time
    return bool(CF_DEAD[0] and CF_RETRY_S > 0 and (now or time.time()) - _CF_DEAD_AT[0] >= CF_RETRY_S)


def _pollinations(prompt, path, style, size=(768, 1344)):
    """Yedek sağlayıcı: Pollinations (anahtar, kayıt, kart yok; anonim istekler yavaş ve sıraya girer). FLUX modeli, 9:16."""
    import time, urllib.parse
    wait = 47 - (time.time() - _LAST_POLL[0])                # anonim sınır: IP başına 45 sn'de 1 görsel (HTTP 402 FREE_LIMIT)
    if wait > 0:
        time.sleep(wait)
    q = urllib.parse.quote(f"{prompt}. {style}, {NEG}"[:900])
    url = f"https://image.pollinations.ai/prompt/{q}?width={size[0]}&height={size[1]}&model=flux&nologo=true&private=true&safe=true"
    last = None
    for k in range(3):
        try:
            r = requests.get(url, timeout=240)
            _LAST_POLL[0] = time.time()
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) > 20000:
                with open(path, "wb") as f:
                    f.write(r.content)
                return "pollinations/flux"
            last = f"HTTP {r.status_code} {r.text[:120] if not r.headers.get('content-type','').startswith('image') else len(r.content)}"
        except Exception as e:
            last = f"{type(e).__name__}"
        time.sleep(47)                                       # anonim sınır: 45 sn'de 1 görsel
    raise RuntimeError(f"Pollinations: {last}")


def generate(prompt, path, style=STYLE, size=(768, 1344)):
    """prompt -> jpg/png dosyası. Sıra: Cloudflare (hızlı, günlük kota) -> Pollinations (kotasız, yavaş). Hepsi düşerse RuntimeError."""
    import time
    prompt = clean(prompt)
    errs = []
    if available() and (not CF_DEAD[0] or cf_retry_due()):
        probe = CF_DEAD[0]
        try:
            m = _cloudflare(prompt, path, style, size)
            if probe:
                print(f"görsel: Cloudflare geri geldi ({time.time() - _CF_DEAD_AT[0]:.0f} sn sonra)")
                CF_DEAD[0] = False
            return m
        except Exception as e:
            errs.append(str(e)[:200])
            print("görsel: Cloudflare yoklandı, hâlâ yok ->" if probe else "görsel: Cloudflare olmadı ->", str(e)[:120])
            if "daily free allocation" in str(e):
                CF_DEAD[0] = True                            # kota hatası: CF_RETRY_S sn Pollinations, sonra yeniden yokla
                _CF_DEAD_AT[0] = time.time()
    if POLL:
        try:
            m = _pollinations(prompt, path, style, size)
            print("görsel: Pollinations ile üretildi")
            return m
        except Exception as e:
            errs.append(str(e)[:200])
    raise RuntimeError(" | ".join(errs) or "görsel sağlayıcı yok")


def cf_size(size):
    """İstenen en-boy oranını koruyup FLUX.2'nin sınırına (256-1920, 16'nın katı) ve 2x3 karoluk bütçeye sığdırır."""
    w, h = size or (768, 1344)
    if w <= h:
        w2, h2 = CF_SIZE[0], CF_SIZE[1]
        w2 = min(w2, int(round(h2 * w / h / 16)) * 16)
    else:
        w2, h2 = CF_SIZE[1], CF_SIZE[0]
        h2 = min(h2, int(round(w2 * h / w / 16)) * 16)
    return max(256, min(1920, w2)), max(256, min(1920, h2))


def _write_cf(r, path):
    """Cloudflare yanıtı: JSON {"result": {"image": base64}} ya da doğrudan görüntü baytları."""
    if r.headers.get("content-type", "").startswith("image/"):
        data = r.content
    else:
        js = r.json()
        res = js.get("result") or {}
        img = res.get("image") if isinstance(res, dict) else None
        if not img:
            raise RuntimeError(f"Cloudflare görsel yok: {str(js)[:160]}")
        data = base64.b64decode(img)
    if len(data) < 5000:
        raise RuntimeError(f"Cloudflare görsel çok küçük ({len(data)} bayt)")
    with open(path, "wb") as f:
        f.write(data)


def _cloudflare(prompt, path, style, size=(768, 1344)):
    text = f"Textless image, {NEG}. {prompt}. {style}, {NEG}"[:2000]
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC}/ai/run/"
    head = {"Authorization": f"Bearer {CF_TOK}"}
    if "flux-2" in CF_MODEL:
        w, h = cf_size(size)
        form = {"prompt": (None, text), "width": (None, str(w)), "height": (None, str(h))}   # FLUX.2: multipart zorunlu, adım sabit
        r = requests.post(url + CF_MODEL, headers=head, files=form, timeout=180)
        if r.status_code == 200:
            _write_cf(r, path)
            return CF_MODEL
        if r.status_code == 429 or "daily free allocation" in r.text:
            raise RuntimeError(f"Cloudflare HTTP {r.status_code} {r.text[:200]}")
        print(f"görsel: {CF_MODEL} olmadı (HTTP {r.status_code} {r.text[:120]}), FLUX.1'e dönülüyor")
    body = {"prompt": text, "steps": 8}   # not: Cloudflare 'seed' alanını kabul etmiyor (HTTP 400)
    r = requests.post(url + CF_FLUX1, headers=head, json=body, timeout=180)
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare HTTP {r.status_code} {r.text[:200]}")
    _write_cf(r, path)
    return CF_FLUX1


if __name__ == "__main__":
    from . import notify, photos

    def _send(path, caption):
        with open(path, "rb") as f:
            requests.post(f"{notify.API}/sendPhoto", data={"chat_id": notify.chat(), "caption": caption},
                          files={"photo": f}, timeout=120)

    p = "/tmp/test_img.jpg"
    try:
        m = generate("a lone robotic rover on the red dusty surface of Mars at golden hour, towering canyon walls, "
                     "fine dust drifting in the low sun, epic scale", p)
        from PIL import Image
        w, h = Image.open(p).size
        _send(p, f"🎨 Görsel üretim testi: {m} ({w}x{h})")
    except Exception as e:
        notify.info(f"⚠️ Görsel üretim testi olmadı: {str(e)[:300]}")
    try:
        meta = photos.fetch_nasa("Saturn rings Cassini")
        if meta:
            _send(os.path.join(photos.DIR, meta["file"]), f"🛰️ NASA arşivi testi: {meta['w']}x{meta['h']} • {photos.credit_line(meta)}"[:1000])
        else:
            notify.info("⚠️ NASA arşivi testi: uygun görsel bulunamadı")
    except Exception as e:
        notify.info(f"⚠️ NASA arşivi testi olmadı: {str(e)[:300]}")
