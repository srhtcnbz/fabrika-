"""İllüstrasyon sahneleri: {"type":"illus","prompt":"..."} için yapay zekâ görseli (fabrika/imggen.py).
Bir videodaki tüm görseller aynı stil tarifiyle üretilir. Görseller fotoğraflarla aynı klasöre (fabrika/_photos) iner,
motor './_photos/<ad>' yolundan okur. Üretilemeyen sahnede src boş kalır; video.py bunu kalite kapısında yakalar."""
import hashlib
import os
from . import imggen
from .photos import DIR

_CACHE = {}


def style_for(brand, look):
    """Gerçekçi görünümde fotogerçekçi sinematik kare; diğer görünümlerde temanın kendi stili."""
    if look == "realistic" or not (brand or {}).get("img_style"):
        return imggen.STYLE
    return brand["img_style"]


def resolve(spec, style, tries=3):
    os.makedirs(DIR, exist_ok=True)
    made = 0
    for i, sc in enumerate(spec.get("scenes", [])):
        if sc.get("type") != "illus":
            continue
        key = hashlib.md5((sc.get("prompt", "") + style).encode()).hexdigest()[:10]
        name = f"i_{key}.jpg"
        if os.path.isfile(os.path.join(DIR, name)):
            _CACHE[key] = f"./_photos/{name}"
        if not _CACHE.get(key):
            for attempt in range(tries):                     # geçici hatalara karşı tekrar dene
                try:
                    imggen.generate(sc["prompt"], os.path.join(DIR, name), style=style)
                    print(f"illüstrasyon üretildi (sahne {i + 1}): {sc['prompt'][:70]}")
                    _CACHE[key] = f"./_photos/{name}"
                    made += 1
                    break
                except Exception as e:
                    print(f"illüstrasyon üretilemedi (sahne {i + 1}, deneme {attempt + 1}): {str(e)[:160]}")
        sc["src"] = _CACHE.get(key)
    return made


def missing(spec):
    """Görseli üretilemeyen illüstrasyon sahnesi sayısı (kalite kapısı için)."""
    return sum(1 for sc in spec.get("scenes", []) if sc.get("type") == "illus" and not sc.get("src"))
