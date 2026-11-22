"""İllüstrasyon sahneleri: {"type":"illus","prompt":"..."} sahneleri için yapay zekâ görseli üretir (fabrika/imggen.py).
Bir videodaki tüm görseller aynı stilde (temanın img_style'ı) ve aynı tohumla üretilir: stil tutarlı olsun.
Üretilemeyen sahnede src boş kalır; motor o sahneyi tema arka planı + yazıyla çizer."""
import hashlib
import os
from . import imggen

DIR = os.path.join(os.path.dirname(__file__), "_photos")
_CACHE = {}


def resolve(spec, style, seed=7):
    os.makedirs(DIR, exist_ok=True)
    made = 0
    for i, sc in enumerate(spec.get("scenes", [])):
        if sc.get("type") != "illus":
            continue
        key = hashlib.md5((sc.get("prompt", "") + style).encode()).hexdigest()[:10]
        name = f"i_{key}.jpg"
        if key not in _CACHE:
            _CACHE[key] = None
            for attempt in range(3):                         # geçici hatalara karşı tekrar dene
                try:
                    imggen.generate(sc["prompt"], os.path.join(DIR, name), style=style + ", no text, no letters, no watermark")
                    _CACHE[key] = f"./_photos/{name}"
                    made += 1
                    break
                except Exception as e:
                    print(f"illüstrasyon üretilemedi (sahne {i + 1}, deneme {attempt + 1}): {str(e)[:160]}")
        sc["src"] = _CACHE[key]
    return made


def missing(spec):
    """Görseli üretilemeyen illüstrasyon sahnesi sayısı (kalite kapısı için)."""
    return sum(1 for sc in spec.get("scenes", []) if sc.get("type") == "illus" and not sc.get("src"))
