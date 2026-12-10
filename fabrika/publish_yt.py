"""YouTube Data API v3 ile Shorts yükleme. Hesap başına bir refresh token (secret YT_REFRESH_<HESAP>).
YT_PRIVACY (public|unlisted|private) ile gizlilik ayarlanır; varsayılan public."""
import os, re
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from . import notify, yt_creds
from .titles import youtube_title, youtube_description


def _tags(item):
    t = [h.lstrip("#") for h in item.get("hashtags", []) if h.lstrip("#")]
    return [x for x in t if re.fullmatch(r"[\w-]{2,30}", x)][:15]


# 8 Ara 2026: KAPALI. Kapak yüklenen ilk 6 videonun 4'ü neredeyse hiç dağıtılmadı (6, 13, 5, 30 izlenme; diğer ikisi 695 ve 1.394);
# kapaksız dönemde bu oran ~45 videoda 3'tü. Yüklemeden hemen sonra videoyu değiştirmek (thumbnails.set) Shorts'un ilk dağıtımını
# bozuyor olabilir. Kanıt kesin değil (aynı gün başka değişiklikler de girdi); birkaç gün kapaksız ölçülecek, sonra karar verilecek.
COVER_ENABLED = False   # 10 Ara ölçüm: kapaklı 8 Ara videoları 2-5 izlenme, kapaksız 9 Ara videoları 317-929. Kapak (thumbnails.set) Shorts dağıtımını kesiyor: açma.
COVER_AT = 1.8          # sn: kanca karesi (başlık + en çarpıcı görsel) tam görünürken


def _ffmpeg():
    """Yayın işinde sistem ffmpeg'i yok (4 Ara: 'No such file: ffprobe' -> kapak atlandı). Önce PATH, yoksa imageio-ffmpeg'in gömülü ikilisi."""
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def cover_frame(path, out=None, at=COVER_AT):
    """Dikey videonun kanca karesini kapak (thumbnail) olarak çıkar: JPEG, < 2 MB. Yatay videoda None (uzun videonun kendi kapağı var).
    ffprobe KULLANMA: yalnız ffmpeg var; boyut 'ffmpeg -i' çıktısından okunur."""
    import subprocess
    try:
        ff = _ffmpeg()
        info = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
        m = re.search(r"Video:.*?\b(\d{2,5})x(\d{2,5})\b", info)
        if not m or int(m.group(1)) >= int(m.group(2)):
            return None
        out = out or os.path.splitext(path)[0] + "_kapak.jpg"
        for q in (3, 6, 10):                              # 2 MB sınırını aşarsa kaliteyi düşür
            subprocess.run([ff, "-y", "-v", "error", "-ss", str(at), "-i", path, "-frames:v", "1", "-q:v", str(q), out], check=True)
            if os.path.getsize(out) < 2_000_000:
                return out
    except Exception as e:
        print(f"kapak karesi çıkarılamadı ({type(e).__name__}: {str(e)[:100]})")
    return None


def set_cover(yt, vid, path):
    """Shorts'a özel kapak (3 Ara 2026: YouTube API'si Shorts kapağını destekliyor). Kapak akışta değil; kanal sayfası, arama ve önerilerde görünür.
    Hata yayını durdurmaz (kanalda özel kapak izni yoksa 403 döner)."""
    if not COVER_ENABLED:
        return False
    img = cover_frame(path)
    if not img:
        return False
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(img, mimetype="image/jpeg")).execute()
        print("kapak yüklendi")
        return True
    except Exception as e:
        print(f"kapak yüklenemedi ({type(e).__name__}: {str(e)[:160]})")
        return False


def upload(account, path, item):
    key = account.upper()
    want = os.environ.get("YT_PRIVACY", "public")
    if want not in ("public", "unlisted", "private"):
        want = "public"
    creds = Credentials(None, refresh_token=yt_creds.token(account),
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token")
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    title = youtube_title(item)
    body = {"snippet": {"title": title,
                        "description": youtube_description(item),
                        "tags": _tags(item), "categoryId": "27", "defaultLanguage": item.get("lang", "tr"), "defaultAudioLanguage": item.get("lang", "tr")},
            "status": {"privacyStatus": want, "selfDeclaredMadeForKids": False}}
    try:
        r = yt.videos().insert(part="snippet,status", body=body,
                               media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True)).execute()
    except RefreshError as e:
        notify.info("🔑 YouTube yetkisi geçersiz/süresi dolmuş (invalid_grant). Yenilemek için bota /youtube yaz ve gelen bağlantıda izin ver; "
                    "gerisi otomatik. Onaylı video bekliyor.")
        raise
    if item.get("series"):                               # serinin oynatma listesine ekle
        try:
            import yaml
            from . import series as seriesmod, storage
            ch = next((c for c in yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"] if c["id"] == item["channel"]), {})
            seriesmod.add(yt, storage.load_meta(), ch.get("series", []), item["series"], r["id"])
        except Exception as e:
            print(f"seri listesine eklenemedi ({type(e).__name__}: {str(e)[:120]})")
    set_cover(yt, r["id"], path)
    got = r.get("status", {}).get("privacyStatus")
    if got and got != want:
        notify.info(f"⚠️ YouTube videoyu '{want}' yerine '{got}' yaptı (doğrulanmamış API projesi kısıtı olabilir): "
                    f"https://youtu.be/{r['id']}")
    return r["id"]
