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
