"""Sahne illüstrasyonu üretimi (Gemini görsel modelleri, GEMINI_API_KEY). Tutarlı stil için her istekte aynı stil tarifi kullanılır.
Kullanım (test): python -m fabrika.imggen"""
import base64
import os
import requests

KEY = os.environ.get("GEMINI_API_KEY", "")
MODELS = [m for m in os.environ.get("FABRIKA_IMG_MODEL", "").split(",") if m] + [
    "gemini-3.1-flash-image-preview", "gemini-2.5-flash-image", "gemini-2.5-flash-image-preview", "gemini-2.0-flash-preview-image-generation"]
STYLE = ("Detailed cinematic digital painting, rich warm lighting, vertical 9:16 composition, the main subject clearly recognizable "
         "and centered in the upper two thirds, no text, no letters, no watermark, no logos.")


def list_image_models():
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200},
                     headers={"x-goog-api-key": KEY}, timeout=60)
    return [m["name"].split("/")[-1] for m in r.json().get("models", []) if "image" in m["name"]]


def generate(prompt, path, style=STYLE):
    last = None
    for model in MODELS:
        body = {"contents": [{"role": "user", "parts": [{"text": f"{prompt}. {style}"}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": KEY}, json=body, timeout=180)
            if r.status_code != 200:
                last = f"{model}: HTTP {r.status_code} {r.text[:160]}"
                print("görsel:", last)
                continue
            part = next(p for p in r.json()["candidates"][0]["content"]["parts"] if "inlineData" in p)
            open(path, "wb").write(base64.b64decode(part["inlineData"]["data"]))
            print(f"görsel: {model} ile üretildi")
            return model
        except Exception as e:
            last = f"{model}: {type(e).__name__} {str(e)[:120]}"
            print("görsel:", last)
    raise RuntimeError(f"görsel üretilemedi ({last})")


if __name__ == "__main__":
    from . import notify
    print("görsel modelleri:", list_image_models())
    p = "/tmp/test_img.png"
    try:
        m = generate("Charles Darwin's 1859 book On the Origin of Species lying open on an old wooden desk in a Victorian study, "
                     "candle light, a quill and a globe nearby", p)
        with open(p, "rb") as f:
            requests.post(f"{notify.API}/sendPhoto", data={"chat_id": notify.chat(), "caption": f"🎨 Görsel üretim testi ({m})"},
                          files={"photo": f}, timeout=120)
    except Exception as e:
        notify.info(f"⚠️ Görsel üretim testi olmadı: {str(e)[:300]}")
