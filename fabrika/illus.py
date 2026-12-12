"""İllüstrasyon sahneleri: {"type":"illus","prompt":"..."} için yapay zekâ görseli (fabrika/imggen.py).
Bir videodaki tüm görseller aynı stil tarifiyle üretilir. Görseller fotoğraflarla aynı klasöre (fabrika/_photos) iner,
motor './_photos/<ad>' yolundan okur. Üretilemeyen sahnede src boş kalır; video.py bunu kalite kapısında yakalar."""
import hashlib
import os
from . import imggen, belgesel
from .photos import DIR

_CACHE = {}
QUOTA = [False]   # Cloudflare günlük ücretsiz kotası bitti mi (bu çalışmada)


def style_for(brand, look):
    """Gerçekçi görünümde fotogerçekçi sinematik kare; diğer görünümlerde temanın kendi stili."""
    if look == "realistic" or not (brand or {}).get("img_style"):
        return imggen.STYLE
    return brand["img_style"]


def resolve(spec, style, tries=3):
    os.makedirs(DIR, exist_ok=True)
    made = 0
    for i, sc in enumerate(spec.get("scenes", [])):
        if sc.get("frames"):                                  # stok video bulundu (stock.py): görsel üretme
            continue
        bgk = sc.get("type") in ("hook", "outro") and sc.get("prompt")     # kanca/kapanış arka plan görseli (bg_src)
        if sc.get("type") != "illus" and not bgk:
            continue
        prompt = belgesel.visual_prompt(spec, sc)
        key = hashlib.md5((prompt + style).encode()).hexdigest()[:10]
        name = f"i_{key}.jpg"
        if os.path.isfile(os.path.join(DIR, name)):
            _CACHE[key] = f"./_photos/{name}"
        if not _CACHE.get(key) and not QUOTA[0]:
            for attempt in range(tries):                     # geçici hatalara karşı tekrar dene
                try:
                    imggen.generate(prompt, os.path.join(DIR, name), style=style)
                    print(f"illüstrasyon üretildi (sahne {i + 1}): {sc['prompt'][:70]}")
                    _CACHE[key] = f"./_photos/{name}"
                    made += 1
                    break
                except Exception as e:
                    print(f"illüstrasyon üretilemedi (sahne {i + 1}, deneme {attempt + 1}): {str(e)[:160]}")
                    if ("daily free allocation" in str(e) or "429" in str(e)[:40]) and (not imggen.POLL or "Pollinations" in str(e)):
                        QUOTA[0] = True                      # kota bitti: tekrar denemek boşuna
                        break
        if bgk:
            if _CACHE.get(key):
                sc["bg_src"] = _CACHE[key]
        else:
            sc["src"] = _CACHE.get(key)
    fill_ends(spec)
    return made


def fill_ends(spec):
    """Kapanışta ne 3D ne görsel varsa (dişli ikonu kalırdı) videonun son illüstrasyonunu arka plan yap; kanca için de aynısı ilk illüstrasyonla.
    30 Kas izleyici eleştirisi: 'son 4 saniye jenerik ikon, izleyici döngüden önce çıkar'."""
    sc = spec.get("scenes") or []
    srcs = [x["src"] for x in sc if x.get("type") == "illus" and x.get("src")]
    if not srcs:
        return
    for x, src, mv in ((sc[-1], srcs[-1], "zoom_out"), (sc[0], srcs[0], "pan_up")):
        if x.get("type") in ("hook", "outro") and not x.get("objects") and not x.get("bg_src") and not x.get("bg_photo"):
            x["bg_src"] = src
            x.setdefault("motion", mv)


def missing(spec):
    """Görseli üretilemeyen illüstrasyon sahnesi sayısı (kalite kapısı için)."""
    return sum(1 for sc in spec.get("scenes", []) if sc.get("type") == "illus" and not sc.get("src"))


STOP = {"a", "an", "the", "of", "in", "on", "with", "and", "from", "at", "to", "by", "seen", "view", "close-up", "extreme",
        "photorealistic", "cinematic", "dramatic", "light", "style", "nasa", "wide", "huge", "giant", "glowing", "bright"}


ADJ = {"tall", "macro", "anonymous", "grey", "gray", "small", "large", "huge", "tiny", "single", "lone", "wild", "young", "old", "dramatic",
       "cinematic", "realistic", "detailed", "beautiful", "giant", "massive", "dark", "bright", "glowing", "ancient", "modern"}   # fotoğraf aramasını bozan sıfatlar


def to_photo_fallback(spec):
    """Görseli üretilemeyen illus sahnesini Wikimedia fotoğraf arka planlı bilgi sahnesine çevirir (kota bitince video yine çıksın).
    Dönen: çevrilen sahne sayısı."""
    n = 0
    for sc in spec.get("scenes", []):
        if sc.get("type") != "illus" or sc.get("src"):
            continue
        words = [w.strip(",.:;'\"") for w in sc.get("prompt", "").split()]
        q = " ".join([w for w in words if w and w.lower() not in STOP and w.lower() not in ADJ][:4])
        cap = sc.get("caption") or [""]
        new = {"type": "fact", "dur": sc.get("dur", 4), "big": [str(cap[0])[:14] or "Peki?"], "text": "", "bg_photo": q}
        for k in ("say", "words"):
            if k in sc:
                new[k] = sc[k]
        sc.clear(); sc.update(new)
        n += 1
    return n
