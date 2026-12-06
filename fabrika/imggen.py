"""Sahne illüstrasyonu üretimi: Cloudflare Workers AI, FLUX.1 schnell (ücretsiz günlük kota, kart yok).
Gizli anahtarlar: CF_ACCOUNT_ID, CF_API_TOKEN. Test: python -m fabrika.imggen (Telegram'a örnek görsel atar)."""
import base64
import os
import requests

CF_ACC, CF_TOK = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", "")
CF_MODEL = os.environ.get("FABRIKA_CF_IMG_MODEL", "@cf/black-forest-labs/flux-1-schnell")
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
_LAST_POLL = [0.0]
POLL = os.environ.get("FABRIKA_POLLINATIONS", "1") not in ("0", "false", "no")


def slow():
    """Görsel üretimi yavaş yolda mı: Cloudflare yok/kota bitti, yalnız Pollinations (IP başına ~47 sn/görsel)."""
    return POLL and (not available() or CF_DEAD[0])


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
    prompt = clean(prompt)
    errs = []
    if available() and not CF_DEAD[0]:
        try:
            return _cloudflare(prompt, path, style)
        except Exception as e:
            errs.append(str(e)[:200])
            print("görsel: Cloudflare olmadı ->", str(e)[:120])
            if "daily free allocation" in str(e):
                CF_DEAD[0] = True                            # günlük kota bitti: bu çalışmada bir daha deneme
    if POLL:
        try:
            m = _pollinations(prompt, path, style, size)
            print("görsel: Pollinations ile üretildi")
            return m
        except Exception as e:
            errs.append(str(e)[:200])
    raise RuntimeError(" | ".join(errs) or "görsel sağlayıcı yok")


def _cloudflare(prompt, path, style):
    body = {"prompt": f"Textless image, {NEG}. {prompt}. {style}, {NEG}"[:2000], "steps": 8}   # not: Cloudflare 'seed' alanını kabul etmiyor (HTTP 400)
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC}/ai/run/{CF_MODEL}",
                      headers={"Authorization": f"Bearer {CF_TOK}"}, json=body, timeout=180)
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare HTTP {r.status_code} {r.text[:200]}")
    with open(path, "wb") as f:
        f.write(base64.b64decode(r.json()["result"]["image"]))
    return CF_MODEL


if __name__ == "__main__":
    from . import notify
    p = "/tmp/test_img.jpg"
    try:
        m = generate("Charles Darwin's 1859 book On the Origin of Species lying open on an old wooden desk in a Victorian study, "
                     "candle light, a quill and a globe nearby", p)
        with open(p, "rb") as f:
            requests.post(f"{notify.API}/sendPhoto", data={"chat_id": notify.chat(), "caption": f"🎨 Görsel üretim testi ({m})"},
                          files={"photo": f}, timeout=120)
    except Exception as e:
        notify.info(f"⚠️ Görsel üretim testi olmadı: {str(e)[:300]}")
