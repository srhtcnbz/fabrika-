"""Rekor kıran rakip Shorts ölçümü (13 Ara 2026, Serhat: "izlenme rekorları kıran videoları ölçmüyorsun").

Her gün (ilk generate'te) YouTube'da Türkçe kısa videoları nişlerimizde tarar, kanal büyüklüğüne göre beklenmedik çok izlenenleri
("outlier": izlenme / abone katı yüksek) biriktirir, kalıplarını yapay zekâya çıkartır ve senaryo istemine koyar:
konu kanıtlanmış mı, başlık nasıl kurulmuş, kanca ne. Kopyalama değil: kanıtlanmış konu + kendi belgesel tarzımız.

Kota: search.list 100 birim; günde QUERIES_PER_DAY sorgu (yükleme başına 1600 birim, günlük 10.000 sınırı paylaşılıyor).
Kullanım: python -m fabrika.main outliers  (ya da generate içinde günde bir kez otomatik)."""
import datetime as dt
import json
import re

from . import storage

NICHES = [
    "uzay bilgileri", "tarih belgesel", "ilginç bilgiler", "bunu biliyor muydun", "hayvanlar belgesel", "okyanus derinlikleri",
    "antik uygarlık", "osmanlı tarihi", "insan vücudu bilgi", "kayıp şehir", "doğa olayları", "türk tarihi", "mısır piramitleri",
    "gizemli yerler", "bilim gerçekleri", "dünya rekorları", "savaş tarihi", "evren gizemleri",
]
QUERIES_PER_DAY = 4
WINDOW_DAYS = 21          # son 3 hafta yayınlananlar
KEEP_DAYS = 45
MIN_VIEWS = 30000
TR = re.compile(r"[çğıöşüÇĞİÖŞÜ]|\b(ve|bir|bu|ne|neden|nasıl|mı|mi|mu|mü|en|kadar|olan|için)\b", re.I)


def _dur(iso):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return 0 if not m else int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)


def score(views, subs, days):
    """Rekor katı: izlenme / kanal abonesi (küçük kanalın patlaması daha anlamlı; abone tabanı 1000'le sınırlanır) ve günlük hız."""
    return round(views / max(subs, 1000), 1), int(views / max(days, 0.5))


def is_turkish(snippet):
    lang = (snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage") or "").lower()
    if lang:
        return lang.startswith("tr")
    return bool(TR.search(snippet.get("title", "")))


def todays_queries(i):
    return [NICHES[(i + k) % len(NICHES)] for k in range(QUERIES_PER_DAY)]


def scan(yt, queries, now=None):
    """queries -> {video_id: kayıt}. Yalnız Türkçe, <= 3 dk, en az MIN_VIEWS izlenme."""
    now = now or dt.datetime.now(dt.timezone.utc)
    after = (now - dt.timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {}
    for q in queries:
        r = yt.search().list(part="id", q=q, type="video", videoDuration="short", regionCode="TR", relevanceLanguage="tr",
                             publishedAfter=after, order="viewCount", maxResults=25).execute()
        for it in r.get("items", []):
            found.setdefault(it["id"]["videoId"], q)
    if not found:
        return {}
    vids = []
    ids = list(found)
    for k in range(0, len(ids), 50):
        vids += yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[k:k + 50])).execute().get("items", [])
    chans = {v["snippet"]["channelId"] for v in vids}
    subs = {}
    cl = list(chans)
    for k in range(0, len(cl), 50):
        for c in yt.channels().list(part="statistics", id=",".join(cl[k:k + 50])).execute().get("items", []):
            subs[c["id"]] = int(c["statistics"].get("subscriberCount") or 0)
    out = {}
    for v in vids:
        sn, st = v["snippet"], v.get("statistics", {})
        views = int(st.get("viewCount") or 0)
        if views < MIN_VIEWS or _dur(v.get("contentDetails", {}).get("duration")) > 180 or not is_turkish(sn):
            continue
        pub = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
        days = (now - pub).total_seconds() / 86400
        s = subs.get(sn["channelId"], 0)
        mult, vpd = score(views, s, days)
        out[v["id"]] = {"title": sn["title"][:120], "channel": sn.get("channelTitle", "")[:40], "subs": s, "views": views,
                        "likes": int(st.get("likeCount") or 0), "comments": int(st.get("commentCount") or 0),
                        "sec": _dur(v["contentDetails"].get("duration")), "published": sn["publishedAt"][:10],
                        "mult": mult, "vpd": vpd, "q": found[v["id"]]}
    return out


def merge(store, new, today):
    store = dict(store or {})
    store.update(new)
    cut = (today - dt.timedelta(days=KEEP_DAYS)).isoformat()
    keep = {k: v for k, v in store.items() if v.get("published", "9") >= cut}
    top = sorted(keep.items(), key=lambda kv: -kv[1]["views"])[:300]
    return dict(top)


def top(store, n=12):
    """Rekor listesi: önce kanal büyüklüğüne göre sıra dışı (kat), sonra hız."""
    vs = [v for v in (store or {}).values() if v.get("views", 0) >= MIN_VIEWS]
    return sorted(vs, key=lambda v: (-v["mult"], -v["vpd"]))[:n]


def lines(vs):
    return [f"- \"{v['title']}\" — {v['views']:,} izlenme, {v['subs']:,} aboneli kanal ({v['mult']}x), {v['sec']} sn, {v['published']}".replace(",", ".")
            for v in vs]


PATTERN = """Aşağıda son 3 haftada Türkiye'de YouTube Shorts'ta kanal büyüklüğüne göre REKOR kıran videolar var (izlenme / abone katı).
Bunlardan bir Türkçe bilgi/belgesel Shorts kanalının (uzay, tarih, doğa, bilim) öğrenmesi gerekenleri çıkar:
1) Hangi KONULAR tekrar tekrar patlıyor (somut, 4-6 madde)
2) BAŞLIK kalıpları (yapı olarak; örnek kalıp ver, başlık kopyalama)
3) İlk 2 saniyelik KANCA ne vaat ediyor (merak, tehlike, rekor, sır, karşılaştırma...)
4) Süre ve tempo eğilimi
5) Bizim yapmamız gereken 5 SOMUT video fikri (Türkçe başlık), kanıtlanmış konuları kendi açımızdan
Kısa ve net yaz, en fazla 1.200 karakter, düz metin.
Videolar:
{rows}"""


def insight(store, ask):
    vs = top(store, 25)
    if len(vs) < 5:
        return ""
    try:
        return ask(PATTERN.format(rows="\n".join(lines(vs))))[:1600].strip()
    except Exception as e:
        print(f"rekor kalıpları çıkarılamadı ({type(e).__name__}: {str(e)[:120]})")
        return ""


def note(meta):
    """Senaryo istemine giden bölüm."""
    o = (meta or {}).get("outliers") or {}
    vs = top(o.get("videos"), 10)
    if not vs:
        return ""
    s = ("\nTÜRKİYE'DE SON 3 HAFTADA REKOR KIRAN SHORTS (rakipler; kanal büyüklüğüne göre sıra dışı izlenenler):\n" + "\n".join(lines(vs)))
    if o.get("insight"):
        s += "\nBu rekorlardan çıkan kalıplar:\n" + o["insight"]
    return s + ("\nKURAL: Konuyu mümkünse bu kanıtlanmış konu ailelerinden seç ve başlığı/kancayı bu kalıplarla kur; başlığı ya da metni "
                "KOPYALAMA, aynı merakı kendi belgesel anlatımımızla ve doğrulanmış bilgiyle yeniden kur.\n")


def run(yt=None, ask=None, notify_fn=None, today=None, force=False):
    today = today or dt.date.today()
    meta = storage.load_meta()
    o = meta.get("outliers") or {}
    if o.get("day") == today.isoformat() and not force:
        return o
    if yt is None:
        from googleapiclient.discovery import build
        from .analytics import _creds
        yt = build("youtube", "v3", credentials=_creds("demiryolu_yt"), cache_discovery=False)
    i = int(o.get("i", 0))
    qs = todays_queries(i)
    try:
        new = scan(yt, qs)
    except Exception as e:
        print(f"rekor taraması yapılamadı ({type(e).__name__}: {str(e)[:160]})")
        return o
    before = set((o.get("videos") or {}).keys())
    o = {"day": today.isoformat(), "i": (i + QUERIES_PER_DAY) % len(NICHES), "videos": merge(o.get("videos"), new, today),
         "insight": o.get("insight", "")}
    if ask:
        o["insight"] = insight(o["videos"], ask) or o["insight"]
    meta = storage.load_meta()
    meta["outliers"] = o
    storage.save_meta(meta)
    fresh = [v for k, v in new.items() if k not in before]
    print(f"rekor taraması: {qs} -> {len(new)} video ({len(fresh)} yeni), toplam {len(o['videos'])}")
    for ln in lines(top(o["videos"], 8)):
        print("REKOR", ln)
    if notify_fn and fresh:
        best = sorted(fresh, key=lambda v: (-v["mult"], -v["views"]))[:5]
        notify_fn("📈 Rekor kıran rakip Shorts (bugünkü tarama):\n" + "\n".join(lines(best))
                  + (("\n\nKalıplar:\n" + o["insight"][:900]) if o.get("insight") else ""))
    return o


if __name__ == "__main__":
    from . import ideas, notify
    print(json.dumps(top(run(ask=ideas._ask, notify_fn=notify.info, force=True).get("videos"), 5), ensure_ascii=False, indent=1))
