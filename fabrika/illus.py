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


KANCA_SEC = """{img} dosyasını Read aracıyla aç: yan yana iki görsel, solda 1, sağda 2. Kısa bir videonun İLK karesi olacak; üstüne şu soru yazılacak:
"{soru}"
Hangisi parmağı kaydırmak üzere olan birini durdurur? Ölçüt sırası: sorudaki olayın SONUCUNU açıkça gösteriyor mu; tek bakışta anlaşılıyor mu;
bozuk yazı, fazla parmak, anlamsız nesne var mı; parlak ve net mi. Sadece JSON döndür: {{"secim": 1 ya da 2}}"""


def kanca_sec(spec, style, ask):
    """25 Ara: ilk kare videonun kaderini belirliyor ama tek denemede ne çıkarsa kullanılıyordu. Açılış görselinden ikinci bir örnek üretir,
    yapay zekâ vaadi daha iyi göstereni seçer. Yalnız hızlı sağlayıcıda (video başına ~156 nöron); hata olursa ilk görsel kalır. Dönen: seçim ya da None."""
    import json
    sc = (spec.get("scenes") or [{}])[0]
    ilk = os.path.join(DIR, os.path.basename(str(sc.get("bg_src") or "")))
    if sc.get("type") != "hook" or sc.get("frames") or not os.path.basename(ilk).startswith("i_") or not os.path.isfile(ilk) or imggen.slow():
        return None
    ikinci = ilk[:-4] + "_2.jpg"
    if os.path.isfile(ikinci):                                    # bu görsel için seçim yapıldı
        return None
    try:
        from PIL import Image
        imggen.generate(belgesel.visual_prompt(spec, sc), ikinci, style=style)
        a, b = (Image.open(p).convert("RGB").resize((540, 960)) for p in (ilk, ikinci))
        yan = Image.new("RGB", (1100, 960), "white")
        yan.paste(a, (0, 0)); yan.paste(b, (560, 0))
        yol = os.path.abspath("_kanca_aday.jpg")                  # çalışma klasöründe: Claude Read izni
        yan.save(yol, quality=85)
        raw = ask(KANCA_SEC.format(img=yol, soru=sc.get("say") or " ".join(sc.get("lines") or [])), image=yol)
        sec = 2 if int(json.loads(raw[raw.index("{"): raw.rindex("}") + 1])["secim"]) == 2 else 1
        if sec == 2:                                              # dosyalar yer değiştirir: önbellek ve bg_src aynı kalır
            ara = ikinci + ".tmp"
            os.replace(ilk, ara); os.replace(ikinci, ilk); os.replace(ara, ikinci)
        print(f"açılış görseli: 2 adaydan {sec}. seçildi")
        return sec
    except Exception as e:
        print(f"açılış görseli seçimi atlandı ({type(e).__name__}: {str(e)[:100]})")
        return None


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
