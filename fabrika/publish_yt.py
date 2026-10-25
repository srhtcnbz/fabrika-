"""YouTube Data API v3 ile Shorts yükleme. Hesap başına bir refresh token (secret)."""
import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def upload(account, path, item):
    key = account.upper()
    creds = Credentials(None, refresh_token=os.environ[f"YT_REFRESH_{key}"],
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token")
    yt = build("youtube", "v3", credentials=creds)
    body = {"snippet": {"title": item["title"][:95] + " #Shorts",
                        "description": item["caption"] + "\n" + " ".join(item["hashtags"]),
                        "categoryId": "22"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    r = yt.videos().insert(part="snippet,status", body=body,
                           media_body=MediaFileUpload(path, resumable=True)).execute()
    return r["id"]
