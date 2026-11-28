"""Sahne illüstrasyonu üretimi: Cloudflare Workers AI, FLUX.1 schnell (ücretsiz günlük kota, kart yok).
Gizli anahtarlar: CF_ACCOUNT_ID, CF_API_TOKEN. Test: python -m fabrika.imggen (Telegram'a örnek görsel atar)."""
import base64
import os
import requests

CF_ACC, CF_TOK = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", "")
CF_MODEL = os.environ.get("FABRIKA_CF_IMG_MODEL", "@cf/black-forest-labs/flux-1-schnell")
STYLE = ("cinematic photorealistic still, natural light, shallow depth of field, highly detailed, vertical 9:16 composition, "
         "the main subject clearly recognizable and centered in the upper two thirds")
NEG = "absolutely no text, no letters, no numbers, no writing, no signs, no captions, no watermark, no logos, no symbols"


def available():
    return bool(CF_ACC and CF_TOK)


def generate(prompt, path, style=STYLE):
    """prompt -> jpg/png dosyası. Hata -> RuntimeError (çağıran yeniden dener)."""
    if not available():
        raise RuntimeError("CF_ACCOUNT_ID / CF_API_TOKEN tanımlı değil")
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
