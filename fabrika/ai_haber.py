"""Yapay Zekâ Gündemi: yapay zekâ şirketlerinin RESMÎ duyurularından günde en fazla 1 haber videosu (6 Ara 2026, Serhat'ın önerisi; 7 gün deneme).
Kural: yalnız şirketin kendi sitesi/blogu kaynak olur (söylenti, sızıntı, üçüncü taraf haber yok); o gün önemli duyuru yoksa video YAPILMAZ,
yerine normal seri videosu gider. Kaynak bağlantısı açıklamaya eklenir. Görsellerde şirket adı/logo/ürün arayüzü kullanılmaz."""
import datetime as dt
import json
import re
from urllib.parse import urlparse

SERIES = "Yapay Zekâ Gündemi"
# şirket -> (resmî alan adları, bakılacak sayfa)
SOURCES = {
    "OpenAI": (("openai.com",), "https://openai.com/news/"),
    "Anthropic": (("anthropic.com",), "https://www.anthropic.com/news"),
    "Google": (("blog.google", "deepmind.google", "ai.google.dev", "developers.googleblog.com"), "https://blog.google/technology/ai/ ve https://deepmind.google/discover/blog/"),
    "Meta": (("ai.meta.com", "about.fb.com"), "https://ai.meta.com/blog/"),
    "Microsoft": (("blogs.microsoft.com", "microsoft.com"), "https://blogs.microsoft.com/ai/"),
    "Mistral": (("mistral.ai",), "https://mistral.ai/news/"),
    "xAI": (("x.ai",), "https://x.ai/news"),
    "Hugging Face": (("huggingface.co",), "https://huggingface.co/blog"),
}
MAX_AGE_DAYS = 3
NAMES = r"(?i)\b(openai|chatgpt|gpt-?\d[\w.]*|sora|anthropic|claude|google|gemini|deepmind|meta ai|meta|llama|microsoft|copilot|mistral|xai|grok|hugging ?face)\b"

PROMPT = """Bugün {today}. Türkçe bir YouTube Shorts kanalı için yapay zekâ şirketlerinin RESMÎ duyurularını tarıyorsun.
Aşağıdaki resmî sayfaları WebFetch ile aç (WebSearch yalnız sayfayı bulmak için; haber sitesi, sosyal medya, söylenti KAYNAK OLAMAZ):
{sources}

SON {days} GÜN içinde yayımlanmış duyurulardan, genel izleyiciyi EN ÇOK ilgilendiren TEK birini seç (yeni model/ürün/özellik, herkesin
kullanabileceği bir yenilik, büyük bir araştırma sonucu). Şunları seçme: iş ortaklığı/yatırım/atama haberleri, yalnız geliştiricileri
ilgilendiren küçük API değişiklikleri, etkinlik duyuruları, daha önce işlenenler:
{used}

Duyurunun kendi sayfasını aç ve OKU. Yalnız o sayfada yazanları kullan; rakamları ve tarihleri sayfadan aynen al, yorum/tahmin ekleme.
ÇIKTI: yalnızca tek satır JSON, başka hiçbir şey yazma.
Uygun duyuru varsa:
{{"sirket":"ürünü/modeli GELİŞTİREN kurum (blog başka bir şirketinse o değil; ör. Hugging Face blogunda Alibaba'nın modeli -> Alibaba)","baslik":"duyurunun Türkçe kısa adı","tarih":"YYYY-AA-GG (sayfadaki yayın tarihi)","url":"duyurunun resmî sayfası",
"olgular":["sayfada yazan 3-5 somut bilgi, her biri tek cümle"],"neden_onemli":"sıradan kullanıcı için ne değişiyor, tek cümle"}}
Yoksa: {{"yok": true}}"""


def ask_web(prompt, web=True):
    """Resmî sayfaları gezen Claude çağrısı (ideas._ask 20 tur/10 dk ile sınırlı; 8 şirket sayfası + duyuru sayfası için yetmez)."""
    import os, subprocess
    cmd = ["claude", "-p", prompt, "--output-format", "text", "--max-turns", "40", "--allowedTools", "WebSearch,WebFetch"]
    if os.environ.get("FABRIKA_MODEL"):
        cmd += ["--model", os.environ["FABRIKA_MODEL"]]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"claude CLI hata: {(r.stderr or r.stdout)[:300]}")
    return r.stdout


def official(url):
    """URL bir şirketin resmî alan adında mı? Dönen: şirket adı ya da None."""
    host = (urlparse(str(url or "")).hostname or "").lower()
    for name, (domains, _) in SOURCES.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return name
    return None


def valid(item, today=None, used=()):
    """Bulunan haber kurallara uyuyor mu: resmî alan adı, son MAX_AGE_DAYS gün, en az 3 olgu, daha önce işlenmemiş."""
    if not isinstance(item, dict) or item.get("yok"):
        return False
    today = today or dt.date.today()
    try:
        d = dt.date.fromisoformat(str(item.get("tarih", ""))[:10])
    except ValueError:
        return False
    facts = [f for f in item.get("olgular") or [] if isinstance(f, str) and len(f) > 15]
    return bool(official(item.get("url")) and 0 <= (today - d).days <= MAX_AGE_DAYS and len(facts) >= 3
                and item.get("baslik") and item.get("url") not in used)


def find(meta, ask, today=None):
    """Günde bir kez resmî duyuru ara; sonucu (bulunamadıysa None) meta'da önbelleğe al. ask = ideas._ask."""
    today = today or dt.date.today()
    cache = meta.get("ai_haber") or {}
    if cache.get("day") == today.isoformat():
        return cache.get("item")
    used = [u for u in meta.get("ai_haber_used", [])][-40:]
    item = None
    try:
        raw = ask(PROMPT.format(today=today.isoformat(), days=MAX_AGE_DAYS,
                                sources="\n".join(f"- {n}: {page}" for n, (_, page) in SOURCES.items()),
                                used="\n".join(f"- {u}" for u in used) or "(yok)"), web=True)
        m = re.search(r"\{.*\}", raw or "", re.S)
        cand = json.loads(m.group(0)) if m else None
        if valid(cand, today, used):
            cand["site"] = official(cand["url"])                # yayımlayan resmî site (alan adından; model yazamaz)
            cand["sirket"] = str(cand.get("sirket") or cand["site"])[:60]   # ürünün sahibi kurum: site ile aynı olmayabilir
            # 7 Ara: Hugging Face blogundaki Alibaba Qwen4 duyurusu "Hugging Face duyurdu" diye etiketlenmişti
            cand["olgular"] = [str(f)[:240] for f in cand["olgular"]][:5]
            item = cand
        else:
            print("yapay zekâ gündemi: uygun resmî duyuru yok ya da doğrulanamadı:", str(cand)[:200])
    except Exception as e:
        print(f"yapay zekâ gündemi araması atlandı ({type(e).__name__}: {str(e)[:120]})")
    meta["ai_haber"] = {"day": today.isoformat(), "item": item}
    return item


def due(ch, q, meta, today):
    """Bu çalışmada haber videosu denensin mi: seri açık, deneme süresi içinde, bugün haber videosu yapılmamış, günün ilk videosu değil."""
    cfg = ch.get("ai_haber") or {}
    if not cfg.get("enabled") or str(today) > str(cfg.get("until", "9999")):
        return False
    mine = [i for i in q if i["channel"] == ch["id"] and i.get("day") == str(today)]
    return bool(len(mine) >= cfg.get("after", 1) and not any(i.get("series") == SERIES for i in mine))


def note(item):
    """Fikir istemine eklenecek haber talimatı."""
    if not item:
        return ""
    facts = "\n".join(f"  - {f}" for f in item["olgular"])
    return (f"\nBU VİDEO BİR YAPAY ZEKÂ HABERİ (seri: \"{SERIES}\"; diğer seri/gündem/kalıp talimatlarının ÖNÜNDE):\n"
            f"Geliştiren: {item['sirket']} | Yayımlandığı resmî site: {item.get('site', item['sirket'])} | Duyuru: {item['baslik']} | "
            f"Tarih: {item['tarih']} | Resmî kaynak: {item['url']}\n"
            "Kimin duyurduğunu doğru söyle: geliştiren kurum ile yayımlayan site farklıysa \"X'in modeli, Y üzerinden yayımlandı\" de.\n"
            f"Resmî sayfada yazan olgular (YALNIZ bunları kullan; ek rakam, tarih, karşılaştırma, tahmin UYDURMA):\n{facts}\n"
            f"Neden önemli: {item.get('neden_onemli', '')}\n"
            "KURALLAR: Başlık haberin kendisi olsun ve şirket adını içersin (ör. \"... yeni modelini duyurdu: ne değişti?\"); 'Ya ...' kalıbı YOK. "
            "İlk cümle haberi söylesin, sonra 'bu ne demek, sana ne faydası var' diye açıkla. Kesin olmayan şeyi 'şirkete göre' diye aktar. "
            "\"claims\" alanına kullandığın her olguyu kaynak adresiyle yaz. Görsel tariflerinde ŞİRKET/ÜRÜN ADI, LOGO, ARAYÜZ, EKRAN GÖRÜNTÜSÜ, "
            "gerçek kişi YOK: soyut ve somut metaforlar kullan (ör. \"a glowing neural network inside a glass sphere\", "
            "\"a person talking to a floating orb of light in a dark room\"). 3D gezegen kullanma; kanca ve kapanış 'prompt' görseli olsun.\n")


def finish(idea, item):
    """Haber videosunu işaretle: seri, kaynak bağlantısı açıklamada, görsel tariflerinden şirket/ürün adları temizlenir."""
    idea["series"] = SERIES
    idea["haber"] = {"url": item["url"], "sirket": item["sirket"], "site": item.get("site"), "tarih": item["tarih"]}
    cap = str(idea.get("caption", "")).strip()
    if item["url"] not in cap:
        idea["caption"] = (cap + f"\n\nKaynak ({item.get('site') or item['sirket']}, {item['tarih']}): {item['url']}").strip()
    for sc in (idea.get("spec") or {}).get("scenes", []) + list(idea.get("scenes") or []):
        if isinstance(sc, dict) and sc.get("prompt"):
            sc["prompt"] = re.sub(r"\s{2,}", " ", re.sub(NAMES, "", sc["prompt"])).strip(" ,") or "abstract glowing neural network, dark background"
    return idea
