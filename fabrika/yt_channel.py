"""Kanal ayarları. python -m fabrika.yt_channel show|apply
show : kanal adı/açıklama/anahtar kelime/dil + son videolar -> logs release'ine channel.json
apply: channel_setup.json'daki açıklama, anahtar kelimeler, varsayılan dil (ve izin verilirse ad) uygulanır; eski videoların
       gizliliği 'hide_old' true ise 'unlisted' yapılır (silinmez)."""
import json, os, subprocess, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

ACCT = os.environ.get("YT_ACCOUNT", "demiryolu_yt").upper()


def _yt():
    cr = Credentials(None, refresh_token=__import__("fabrika.yt_creds", fromlist=["x"]).token(ACCT.lower()), client_id=os.environ["YT_CLIENT_ID"],
                     client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    return build("youtube", "v3", credentials=cr, cache_discovery=False)


def _upload(name, data):
    open(name, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=1))
    repo = os.environ["GITHUB_REPOSITORY"]
    if subprocess.run(["gh", "release", "view", "logs", "-R", repo], capture_output=True).returncode:
        subprocess.run(["gh", "release", "create", "logs", "-R", repo, "--title", "logs", "--notes", "tanı"])
    subprocess.run(["gh", "release", "upload", "logs", name, "-R", repo, "--clobber"], check=True)


def _videos(yt, uploads):
    out, tok = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=tok).execute()
        ids = [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        if ids:
            v = yt.videos().list(part="snippet,status,statistics", id=",".join(ids)).execute()
            out += [{"id": x["id"], "title": x["snippet"]["title"], "privacy": x["status"]["privacyStatus"],
                     "views": x["statistics"].get("viewCount"), "published": x["snippet"]["publishedAt"][:10],
                     "lang": x["snippet"].get("defaultAudioLanguage")} for x in v["items"]]
        tok = r.get("nextPageToken")
        if not tok or len(out) >= 200:
            return out


def show():
    yt = _yt()
    c = yt.channels().list(part="snippet,brandingSettings,statistics,status,contentDetails", mine=True).execute()["items"][0]
    data = {"id": c["id"], "title": c["snippet"]["title"], "handle": c["snippet"].get("customUrl"),
            "description": c["snippet"].get("description"), "country": c["snippet"].get("country"),
            "defaultLanguage": c["brandingSettings"].get("channel", {}).get("defaultLanguage"),
            "keywords": c["brandingSettings"].get("channel", {}).get("keywords"), "stats": c["statistics"],
            "madeForKids": c.get("status", {}).get("madeForKids"),
            "videos": _videos(yt, c["contentDetails"]["relatedPlaylists"]["uploads"])}
    _upload("channel.json", data)
    import requests                                      # logo ve kapak: iki kanalın görünümünü karşılaştırmak için
    th = c["snippet"].get("thumbnails", {})
    for name, url in (("logo", (th.get("high") or th.get("default") or {}).get("url")),
                      ("kapak", (c["brandingSettings"].get("image", {}).get("bannerExternalUrl") or ""))):
        if url:
            f = f"{name}_{ACCT.lower()}.jpg"
            open(f, "wb").write(requests.get(url + ("=w2560" if name == "kapak" else ""), timeout=60).content)
            subprocess.run(["gh", "release", "upload", "logs", f, "-R", os.environ["GITHUB_REPOSITORY"], "--clobber"], check=True)
    print(json.dumps({k: v for k, v in data.items() if k != "videos"}, ensure_ascii=False), len(data["videos"]), "video")


def apply():
    own = f"channel_setup_{ACCT.lower()}.json"              # kanal başına ayar; ana kanal eski dosyayı kullanır
    if ACCT != "DEMIRYOLU_YT" and not os.path.exists(own):
        sys.exit(f"{own} yok: başka kanalın ayarı bu kanala yazılmaz")
    cfg = json.load(open(own if os.path.exists(own) else "channel_setup.json", encoding="utf-8"))
    yt = _yt()
    c = yt.channels().list(part="brandingSettings,snippet,contentDetails", mine=True).execute()["items"][0]
    ch = c["brandingSettings"].setdefault("channel", {})
    for k_cfg, k_api in (("description", "description"), ("keywords", "keywords"), ("defaultLanguage", "defaultLanguage"),
                         ("country", "country"), ("title", "title")):
        if cfg.get(k_cfg):
            ch[k_api] = cfg[k_cfg]
    res = {"before_title": c["snippet"]["title"]}
    body = {"channel": ch}
    if cfg.get("banner") and os.path.exists(cfg["banner"]):
        try:
            from googleapiclient.http import MediaFileUpload
            up = yt.channelBanners().insert(media_body=MediaFileUpload(cfg["banner"], mimetype="image/jpeg")).execute()
            body["image"] = {"bannerExternalUrl": up["url"]}
            res["banner"] = "yüklendi"
        except Exception as e:
            res["banner"] = f"hata: {str(e)[:300]}"
    try:
        yt.channels().update(part="brandingSettings", body={"id": c["id"], "brandingSettings": body}).execute()
        res["update"] = "ok"
    except Exception as e:
        res["update"] = f"hata: {str(e)[:300]}"
    if cfg.get("hide_old"):
        hidden = []
        for v in _videos(yt, c["contentDetails"]["relatedPlaylists"]["uploads"]):
            if v["privacy"] == "public" and (v.get("lang") or "tr").startswith("tr"):
                full = yt.videos().list(part="status", id=v["id"]).execute()["items"][0]
                full["status"]["privacyStatus"] = "unlisted"
                yt.videos().update(part="status", body={"id": v["id"], "status": full["status"]}).execute()
                hidden.append(v["title"])
        res["hidden"] = hidden
    after = yt.channels().list(part="snippet,brandingSettings", mine=True).execute()["items"][0]
    res["after"] = {"title": after["snippet"]["title"], "description": after["snippet"].get("description"),
                    "keywords": after["brandingSettings"].get("channel", {}).get("keywords"),
                    "defaultLanguage": after["brandingSettings"].get("channel", {}).get("defaultLanguage")}
    _upload("channel_apply.json", res)
    print(json.dumps(res, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    {"show": show, "apply": apply}[sys.argv[1] if len(sys.argv) > 1 else "show"]()
