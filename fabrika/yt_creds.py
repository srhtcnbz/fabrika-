"""YouTube kimliği: refresh token önce şifreli depodaki (meta["yt_refresh"]) kayıttan, yoksa YT_REFRESH_<HESAP> secret'ından okunur.
3 Ara 2026: yetki yenilenince anahtarı elle GitHub secret'ına yapıştırma adımı kalktı; youtube-auth iş akışı depoya kendisi yazar."""
import os

_CACHE = {}


def token(account):
    if account not in _CACHE:
        t = None
        try:
            from . import storage
            t = (storage.load_meta().get("yt_refresh") or {}).get(account)
        except Exception as e:
            print(f"yt_creds: depo okunamadı ({type(e).__name__}), secret kullanılacak")
        _CACHE[account] = t or os.environ.get(f"YT_REFRESH_{account.upper()}", "")
    return _CACHE[account]


def creds(account):
    from google.oauth2.credentials import Credentials
    return Credentials(None, refresh_token=token(account), client_id=os.environ["YT_CLIENT_ID"],
                       client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
