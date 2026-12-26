"""İkiz video (22 Ara 2026, Serhat: "neden kanallardaki videolar farklı, aynı videoları kullansak ya?").

Her kanalın kendi yazdığı videonun tarifi (sahneler + SEÇİLMİŞ stok çekim kimlikleri) meta["ikiz"] deposunda saklanır. Öteki kanal
aynı sahneleri ve çekimleri kendi dilinde yayınlar. "Hangisi iyi gidiyorsa diğerini ona uydur, fifty fifty de olabilir" (aynı gün):
iki yön de açık, kanalın en çok yarısı ikiz; ikiz yalnız kaynağı ALAN kanalın medyanından çok izlendiyse yapılır, yoksa kanal kendi
videosunu üretir."""
import copy
import datetime as dt
import json
import statistics

from . import spec as specmod

MAX = 60              # depo sınırı (kuyruk/meta şişmesin)
MAX_AGE_DAYS = 21
MIN_IZLENME = 100     # alan kanalın medyanı çok düşükse bile bundan az izlenmiş video "iyi gitti" sayılmaz
METIN = ("lines", "sub", "say", "caption", "text", "title", "items", "big", "bilgi")
ATLA_SERI = {"Gökyüzü Takvimi", "Yapay Zekâ Gündemi"}    # tarihe bağlı içerik: ertesi güne taşınmaz
# render sırasında eklenen alanlar: kareler çalışmadan çalışmaya kaybolur, yeniden indirilir
GECICI = ("frames", "fps_v", "t0f", "src", "bg_src", "words", "shot", "_stock_id", "_credit")


MIN_YAS_S = 12       # 24 Ara: 24 saatti; ölçüm günde bir sabah yapıldığı için dünün eşiği geçmiş videosu (18 saatte 823) bir gün daha bekliyordu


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
    """Video kuyruğa girince tarifini depoya koy. İkizin ikizi yapılmaz; düşük puanlı, yedek metinli, haber, fragman ve tarihe bağlı
    video saklanmaz."""
    if not t or item.get("ikiz") or item.get("low") or item.get("fallback") or item.get("haber") or item.get("fragman") or item.get("series") in ATLA_SERI:
        return False
    d = [x for x in meta.get("ikiz", []) if x["id"] != item["id"]]
    d.append({**t, "id": item["id"], "channel": item["channel"], "day": item["day"], "title": item["title"], "hashtags": item.get("hashtags", []),
              "claims": item.get("claims", []), "score": item.get("score"), "used": False})
    meta["ikiz"] = [x for ch in dict.fromkeys(y["channel"] for y in d) for x in [z for z in d if z["channel"] == ch][-MAX:]]   # kanal başına sınır
    return True


def perf_of(meta, channel, primary):
    return (meta.get("perf") if channel == primary else ((meta.get("perf_other") or {}).get(channel) or {}).get("perf")) or {}


def esik(meta, channel, primary):
    """Alan kanalın son 10 gündeki (48 saatini doldurmuş) medyan izlenmesi: ikiz bunu geçen videodan yapılır."""
    v = [p.get("views", 0) for p in perf_of(meta, channel, primary).values() if 48 <= p.get("age_h", 0) <= 240]
    return max(MIN_IZLENME, statistics.median(v) if v else 0)


def sirasi(made):
    """Yarı yarıya: günün 2., 4. ... videosu ikiz sırasıdır (made = bugün üretilmiş sayı)."""
    return made % 2 == 1


def sec(meta, q, today, source, target, primary):
    """source kanalının target kanalın medyanından çok izlenmiş, kullanılmamış videolarından en çok izleneni; yoksa None."""
    perf, sinir, out = perf_of(meta, source, primary), esik(meta, target, primary), []
    for k in meta.get("ikiz", []):
        if k.get("channel") != source or k.get("used") or (today - dt.date.fromisoformat(k["day"][:10])).days > MAX_AGE_DAYS:
            continue
        it = next((i for i in q if i["id"] == k["id"]), None)
        p = perf.get(((it or {}).get("results") or {}).get("youtube")) or {}
        if p.get("age_h", 0) >= MIN_YAS_S and p.get("views", 0) > sinir:
            out.append((p["views"], k["day"], k))
    return max(out, key=lambda x: x[:2])[2] if out else None


def kullanildi(meta, kid):
    for k in meta.get("ikiz", []):
        if k["id"] == kid:
            k["used"] = True


DIL = {"en": "natural, spoken American English", "tr": "natural, spoken Turkish (Türkçe, doğal belgesel anlatımı; use correct Turkish letters)"}
CEVIRI = """Translate this YouTube Shorts documentary into {dil}. The footage stays exactly the same, so every
scene must still say the same thing at the same moment.
Rules:
- Return the SAME number of scenes in the same order, and in each scene the SAME keys with the same number of list items.
- "say": plain narration, about the same length as the original line or shorter. No filler. Keep every number, unit and fact exactly; add nothing.
- The first scene's "say" and "lines" stay one curiosity question.
- "lines": each at most 18 characters. "caption" items: at most 28 characters. "big" items: at most 14 characters.
  "bilgi" (on-screen fact card): at most 40 characters. Keep *asterisks* around the
  emphasized words, if the original has them.
- "title": a curiosity question, at most 55 characters, no "did you know", no hashtag. "description": 1-3 sentences. "hashtags": 4-6 tags in the target language.
- If the text depends on one culture or on wordplay and makes no sense to a viewer of the target language, return {{"skip": "short reason"}} instead.{mevcut}
Original video:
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


MEVCUT = """
- This channel has already published the videos below. If the original answers the same question as one of them (same topic, even
  with different wording), return {{"skip": "same topic: <that title>"}} instead.
  {basliklar}"""


def basliklar(meta, q, kanal, primary):
    """Alan kanalın bildiğimiz bütün başlıkları: kuyruk (bekleyenler dahil) + YouTube'dan ölçülen videolar. İkiz bunlarla aynı konuysa yapılmaz."""
    b = [i["title"] for i in q if i.get("channel") == kanal and i.get("title")]
    b += [p["title"] for p in perf_of(meta, kanal, primary).values() if p.get("title")]
    if kanal == primary:
        b += meta.get("channel_titles") or []
    return list(dict.fromkeys(b))


def cevir(kayit, ask, lang="en", mevcut=None):
    """Tarif -> hedef dilde üretime hazır fikir. Kültüre bağlı içerikte ya da konu alan kanalda (mevcut: başlıkları) zaten varsa None;
    iki denemede de yapı bozuksa hata."""
    from .ideas import _duplicate_of
    src = {"title": kayit["title"], "description": kayit.get("caption", ""), "claims": kayit.get("claims", []),
           "scenes": [{k: sc[k] for k in METIN if sc.get(k)} for sc in kayit["scenes"]]}
    prompt = CEVIRI.format(dil=DIL[lang], src=json.dumps(src, ensure_ascii=False),
                           mevcut=MEVCUT.format(basliklar=json.dumps(list(mevcut)[-40:], ensure_ascii=False)) if mevcut else "")
    err = None
    for _ in range(2):
        try:
            raw = ask(prompt + (f"\nYour previous answer was rejected: {err}" if err else ""))
            res = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
            if res.get("skip"):
                print("ikiz: bu video öteki dile taşınmadı:", str(res["skip"])[:120])
                return None
            sp = specmod.validate({"scenes": birlestir(kayit["scenes"], res["scenes"]), "brand_id": kayit["brand_id"], "muzik": kayit.get("muzik")})
            if len(sp["scenes"]) != len(kayit["scenes"]):
                raise ValueError("sahne kaybı")
            title = str(res["title"]).strip()
            if not title:
                raise ValueError("başlık boş")
            dup = _duplicate_of(title, mevcut)
            if dup:                                            # çevirmen fark etmese de: aynı konu bu kanalda bir kez daha yayınlanmasın
                print(f"ikiz: bu konu kanalda zaten var, atlandı: {title} ~ {dup}")
                return None
            sp.update(lang=lang, voice_style="belgesel", story_locked=True)      # story_locked: fotoğraf önerisi eklenmesin
            return {"title": title[:95], "caption": str(res.get("description", "")), "hashtags": [str(h) for h in res.get("hashtags", [])][:6],
                    "claims": res.get("claims") or [], "spec": sp, "fallback": False, "score": kayit.get("score"), "ikiz": kayit["id"]}
        except (ValueError, KeyError, TypeError, AttributeError, specmod.SpecError) as e:
            err = str(e)[:200]
            print("ikiz çevirisi geçersiz:", err)
    raise ValueError(f"ikiz çevirisi iki denemede geçersiz: {err}")
