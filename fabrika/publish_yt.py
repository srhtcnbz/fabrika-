"""YouTube Data API v3 ile Shorts yükleme. Hesap başına bir refresh token (secret YT_REFRESH_<HESAP>).
YT_PRIVACY (public|unlisted|private) ile gizlilik ayarlanır; varsayılan public."""
import os, re
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from . import notify


def _tags(item):
    t = [h.lstrip("#") for h in item.get("hashtags", []) if h.lstrip("#")]
    return [x for x in t if re.fullmatch(r"[\w-]{2,30}", x)][:15]


def upload(account, path, item):
    key = account.upper()
    want = os.environ.get("YT_PRIVACY", "public")
    if want not in ("public", "unlisted", "private"):
        want = "public"
    creds = Credentials(None, refresh_token=os.environ[f"YT_REFRESH_{key}"],
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token")
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    title = item["title"]
    if item.get("series") and item.get("series_no"):
        full = f"{item['series']} #{item['series_no']}: {title}"
        title = full if len(full) <= 90 else title
    body = {"snippet": {"title": title[:90] + " #Shorts",
                        "description": item["caption"] + "\n\n" + " ".join(item["hashtags"]) + "\n#Shorts",
                        "tags": _tags(item), "categoryId": "27", "defaultLanguage": item.get("lang", "tr"), "defaultAudioLanguage": item.get("lang", "tr")},
            "status": {"privacyStatus": want, "selfDeclaredMadeForKids": False}}
    try:
        r = yt.videos().insert(part="snippet,status", body=body,
                               media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True)).execute()
    except RefreshError as e:
        notify.info("🔑 YouTube yetkisi geçersiz/süresi dolmuş (invalid_grant). 'youtube-auth' iş akışını yeniden çalıştırıp "
                    f"yeni refresh token'ı YT_REFRESH_{key} secret'ına yaz. Onaylı video bekliyor.")
        raise
    if item.get("series"):                               # serinin oynatma listesine ekle
        try:
            import yaml
            from . import series as seriesmod, storage
            ch = next((c for c in yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"] if c["id"] == item["channel"]), {})
            seriesmod.add(yt, storage.load_meta(), ch.get("series", []), item["series"], r["id"])
        except Exception as e:
            print(f"seri listesine eklenemedi ({type(e).__name__}: {str(e)[:120]})")
    got = r.get("status", {}).get("privacyStatus")
    if got and got != want:
        notify.info(f"⚠️ YouTube videoyu '{want}' yerine '{got}' yaptı (doğrulanmamış API projesi kısıtı olabilir): "
                    f"https://youtu.be/{r['id']}")
    return r["id"]
