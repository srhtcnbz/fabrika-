"""İkiz video (22 Ara 2026, Serhat: "neden kanallardaki videolar farklı, aynı videoları kullansak ya?").

Türkçe kanalda üretilen videonun tarifi (sahneler + SEÇİLMİŞ stok çekim kimlikleri) meta["ikiz"] deposunda saklanır. İngilizce kanal
kendi senaryosunu yazmak yerine depodaki en iyi videoyu alır: aynı sahneler, aynı çekimler; yalnız metin İngilizceye çevrilir ve
seslendirme İngilizce yapılır. Türkçede izlenmiş video öne geçer (konu izleyicide denenmiş olur). Uygun video yoksa ya da çeviri
bozuksa kanal eskisi gibi kendi videosunu üretir."""
import copy
import datetime as dt
import json

from . import spec as specmod

MAX = 60              # depo sınırı (kuyruk/meta şişmesin)
MAX_AGE_DAYS = 21
VARSAYILAN = 300      # henüz ölçülmemiş video, kanal medyanı kadar izlenmiş sayılır (22 Ara medyan 306)
METIN = ("lines", "sub", "say", "caption", "text", "title", "items", "big")
ATLA_SERI = {"Gökyüzü Takvimi", "Yapay Zekâ Gündemi"}    # tarihe bağlı içerik: ertesi güne taşınmaz
# render sırasında eklenen alanlar: kareler çalışmadan çalışmaya kaybolur, yeniden indirilir
GECICI = ("frames", "fps_v", "t0f", "src", "bg_src", "words", "shot", "_stock_id")


def tarif(idea, spec):
    """Seslendirmeden ÖNCEKİ son senaryo: çekim bölme ve süre uzatma uygulanmamış, stok sorgusu yerine seçilmiş çekimin kimliği."""
    scenes = []
    for sc in spec.get("scenes", []):
        s = {k: copy.deepcopy(v) for k, v in sc.items() if k not in GECICI}
        vid = str(sc.get("_stock_id") or "")
        if vid and sc.get("frames"):
            s["stock"] = vid if ":" in vid else f"pexels:{vid}"
        scenes.append(s)
    return {"scenes": scenes, "brand_id": spec.get("brand_id"), "muzik": spec.get("muzik"), "caption": aciklama(idea.get("caption", ""))}


def aciklama(cap):
    """Kaynak satırları ve yapay zekâ notu çıkar: ikiz kendi kaynak satırlarını üretir."""
    return "\n".join(l for l in str(cap).splitlines() if not l.startswith(("Video:", "İllüstrasyonlar yapay"))).strip()


def sakla(meta, item, t):
    """Türkçe video kuyruğa girince tarifini depoya koy. Düşük puanlı, yedek metinli, haber, fragman ve tarihe bağlı video saklanmaz."""
    if not t or item.get("low") or item.get("fallback") or item.get("haber") or item.get("fragman") or item.get("series") in ATLA_SERI:
        return False
    d = [x for x in meta.get("ikiz", []) if x["id"] != item["id"]]
    d.append({**t, "id": item["id"], "day": item["day"], "title": item["title"], "hashtags": item.get("hashtags", []),
              "claims": item.get("claims", []), "score": item.get("score"), "used": False})
    meta["ikiz"] = d[-MAX:]
    return True


def deger(kayit, q, perf):
    it = next((i for i in q if i["id"] == kayit["id"]), None)
    if not it or it.get("status") == "rejected":
        return None                                            # reddedilen video ikizlenmez
    p = (perf or {}).get((it.get("results") or {}).get("youtube")) or {}
    return p.get("views", 0) if p.get("age_h", 0) >= 24 else VARSAYILAN


def sec(meta, q, today):
    """En değerli kullanılmamış tarif: önce Türkçede en çok izlenen, eşitlikte öz puanı yüksek ve yeni olan."""
    out = []
    for k in meta.get("ikiz", []):
        if k.get("used") or (today - dt.date.fromisoformat(k["day"][:10])).days > MAX_AGE_DAYS:
            continue
        v = deger(k, q, meta.get("perf"))
        if v is not None:
            out.append((v, k.get("score") or 0, k["day"], k))
    return max(out, key=lambda x: x[:3])[3] if out else None


def kullanildi(meta, kid):
    for k in meta.get("ikiz", []):
        if k["id"] == kid:
            k["used"] = True


CEVIRI = """Translate this Turkish YouTube Shorts documentary into natural, spoken American English. The footage stays exactly the same, so every
scene must still say the same thing at the same moment.
Rules:
- Return the SAME number of scenes in the same order, and in each scene the SAME keys with the same number of list items.
- "say": plain narration, about the same length as the Turkish line or shorter. No filler. Keep every number, unit and fact exactly; add nothing.
- The first scene's "say" and "lines" stay one curiosity question.
- "lines": each at most 18 characters. "caption" items: at most 28 characters. "big" items: at most 14 characters. Keep *asterisks* around the
  emphasized words, if the Turkish has them.
- "title": a curiosity question, at most 55 characters, no "did you know", no hashtag. "description": 1-3 sentences. "hashtags": 4-6 English tags.
- If the text depends on Turkish culture or wordplay and makes no sense to an American viewer, return {{"skip": "short reason"}} instead.
Turkish video:
{src}
Return only JSON: {{"title": "...", "description": "...", "hashtags": ["#..."], "claims": ["..."], "scenes": [{{...only the text keys...}}]}}"""


def birlestir(scenes, ceviri):
    """Yalnız metin alanları çeviriden alınır; çekim, süre, hareket ve tür kaynaktan kalır. Yapı uymuyorsa ValueError."""
    if len(ceviri) != len(scenes):
        raise ValueError(f"sahne sayısı farklı: {len(ceviri)} != {len(scenes)}")
    out = []
    for i, (sc, tr) in enumerate(zip(scenes, ceviri)):
        n = copy.deepcopy(sc)
        for k in METIN:
            if not sc.get(k):
                continue
            v = tr.get(k)
            if not v or isinstance(v, list) != isinstance(sc[k], list):
                raise ValueError(f"sahne {i}: {k} çevrilmedi")
            n[k] = v
        out.append(n)
    return out


def cevir(kayit, ask, lang="en"):
    """Tarif -> üretime hazır İngilizce fikir. Kültüre bağlı içerikte None; iki denemede de yapı bozuksa hata."""
    src = {"title": kayit["title"], "description": kayit.get("caption", ""), "claims": kayit.get("claims", []),
           "scenes": [{k: sc[k] for k in METIN if sc.get(k)} for sc in kayit["scenes"]]}
    prompt = CEVIRI.format(src=json.dumps(src, ensure_ascii=False))
    err = None
    for _ in range(2):
        try:
            raw = ask(prompt + (f"\nYour previous answer was rejected: {err}" if err else ""))
            res = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
            if res.get("skip"):
                print("ikiz: bu video İngilizceye taşınmadı:", str(res["skip"])[:120])
                return None
            sp = specmod.validate({"scenes": birlestir(kayit["scenes"], res["scenes"]), "brand_id": kayit["brand_id"], "muzik": kayit.get("muzik")})
            if len(sp["scenes"]) != len(kayit["scenes"]):
                raise ValueError("sahne kaybı")
            title = str(res["title"]).strip()
            if not title:
                raise ValueError("başlık boş")
            sp.update(lang=lang, voice_style="belgesel", story_locked=True)      # story_locked: fotoğraf önerisi eklenmesin
            return {"title": title[:95], "caption": str(res.get("description", "")), "hashtags": [str(h) for h in res.get("hashtags", [])][:6],
                    "claims": res.get("claims") or [], "spec": sp, "fallback": False, "score": kayit.get("score"), "ikiz": kayit["id"]}
        except (ValueError, KeyError, TypeError, AttributeError, specmod.SpecError) as e:
            err = str(e)[:200]
            print("ikiz çevirisi geçersiz:", err)
    raise ValueError(f"ikiz çevirisi iki denemede geçersiz: {err}")
