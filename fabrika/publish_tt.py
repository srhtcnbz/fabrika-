"""TikTok Content Posting API (resmi). NOT: uygulama TikTok denetiminden geçmeden
yüklenen videolar sadece 'özel' (SELF_ONLY) olur. Denetim sürerken video taslak/özel
çıkar, sen telefondan tek dokunuşla herkese açarsın."""
import os, requests

API = "https://open.tiktokapis.com/v2/post/publish/video/init/"


def _access_token(account):
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": os.environ["TT_CLIENT_KEY"], "client_secret": os.environ["TT_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": os.environ[f"TT_REFRESH_{account.upper()}"]})
    r.raise_for_status()
    return r.json()["access_token"]


def upload(account, path, item):
    tok = _access_token(account)
    size = os.path.getsize(path)
    init = requests.post(API, headers={"Authorization": f"Bearer {tok}"}, json={
        "post_info": {"title": (item["caption"] + " " + " ".join(item["hashtags"]))[:2200],
                      "privacy_level": os.environ.get("TT_PRIVACY", "SELF_ONLY")},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                        "chunk_size": size, "total_chunk_count": 1}}).json()
    up = init["data"]["upload_url"]
    requests.put(up, data=open(path, "rb"), headers={
        "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size-1}/{size}"}).raise_for_status()
    return init["data"]["publish_id"]
