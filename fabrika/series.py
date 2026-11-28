"""Kanal serileri: her video bir seriye ait olur, numaralanır ve serinin YouTube oynatma listesine eklenir.
Kanaldaki diğer sistemin (Grokbot) videoları da başlıklarına göre serilere yerleştirilir: kanal tek bir yapı gibi görünsün.
Seriler channels.yaml 'series' listesinde: {name, desc, keys: [başlıkta geçerse bu seriye ait sayılacak kelimeler]}."""
from . import storage


def _norm(s):
    return str(s).replace("İ", "i").replace("I", "ı").lower()


def classify(series, title):
    t = _norm(title)
    for s in series:
        if _norm(s["name"]) in t or any(_norm(k) in t for k in s.get("keys", [])):
            return s["name"]
    return None


def _playlist(yt, meta, name, desc):
    pl = meta.setdefault("playlists", {})
    if name in pl:
        return pl[name]
    r = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": name, "description": desc, "defaultLanguage": "tr"},
        "status": {"privacyStatus": "public"}}).execute()
    pl[name] = r["id"]
    storage.save_meta(meta)
    return r["id"]


def add(yt, meta, series, name, video_id):
    s = next((x for x in series if x["name"] == name), None)
    if not s:
        return False
    done = meta.setdefault("pl_done", [])
    if video_id in done:
        return True
    yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": _playlist(yt, meta, name, s.get("desc", "")),
                                                                "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    done.append(video_id)
    meta["pl_done"] = done[-500:]
    storage.save_meta(meta)
    return True


def sweep(yt, meta, series, videos):
    """Kanaldaki (her kaynaktan) seriye uyan ama listede olmayan videoları listelere ekle. videos: [(id, title)]"""
    n = 0
    for vid, title in videos:
        if vid in meta.get("pl_done", []):
            continue
        name = classify(series, title)
        if name:
            try:
                n += add(yt, meta, series, name, vid)
            except Exception as e:
                print(f"seri listesi eklenemedi ({type(e).__name__}: {str(e)[:120]})")
                break
    return n


def next_no(meta, name):
    c = meta.setdefault("series_n", {})
    c[name] = c.get(name, 0) + 1
    return c[name]


def stats(series, perf):
    """Seri başına: video sayısı, ortalama günlük izlenme, ortalama izlenme yüzdesi (en az 24 saatlik videolar)."""
    out = {x["name"]: {"n": 0, "views": 0.0, "pct": [], "all": 0} for x in series}
    for p in perf.values():
        name = p.get("series") or classify(series, p.get("title", ""))
        if name not in out:
            continue
        out[name]["all"] += 1
        if p.get("age_h", 0) < 24:
            continue
        out[name]["n"] += 1
        out[name]["views"] += p.get("per_day", 0)
        if p.get("avg_pct"):
            out[name]["pct"].append(p["avg_pct"])
    for v in out.values():
        v["avg"] = v["views"] / v["n"] if v["n"] else None
        v["pct"] = round(sum(v["pct"]) / len(v["pct"]), 1) if v["pct"] else None
    return out


def pick(series, perf, explore=0.3, seed=None, test=None, test_n=3, made=None):
    """Sıradaki videonun serisi. 'test' listesindeki adaylar (2. kanal ölçümü) her biri test_n videoya ulaşana kadar öncelikli;
    sonra 'explore' oranında en az denenmiş seri, kalanında en iyi gidenlerden biri (kazananı büyüt)."""
    import datetime as dt, random
    rnd = random.Random(seed if seed is not None else dt.date.today().toordinal())
    st = stats(series, perf)
    for n, c in (made or {}).items():                   # kuyruktaki (henüz istatistiğe girmemiş) videoları da say
        if n in st:
            st[n]["all"] = max(st[n]["all"], c)
    pend = [n for n in (test or []) if n in st and st[n]["all"] < test_n]
    if pend:
        least = min(st[n]["all"] for n in pend)
        return rnd.choice([n for n in pend if st[n]["all"] == least]), "test"
    tried = [n for n, v in st.items() if v["avg"] is not None and v["n"] >= 2]
    if rnd.random() < explore or len(tried) < 2:
        least = min(v["all"] for v in st.values())
        return rnd.choice([n for n, v in st.items() if v["all"] == least]), "deneme"
    score = {n: st[n]["avg"] * (1 + (st[n]["pct"] or 50) / 100) for n in tried}
    top = sorted(tried, key=lambda n: -score[n])[:3]
    return rnd.choices(top, weights=[3, 2, 1][:len(top)])[0], "kazanan"
