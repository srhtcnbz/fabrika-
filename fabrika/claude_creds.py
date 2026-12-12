"""Claude abonelik anahtarı (CLAUDE_CODE_OAUTH_TOKEN) nereden okunur: önce şifreli depo (claude-auth iş akışı telefondan
yeniler ve buraya yazar), yoksa GitHub secret. 12 Ara: secret iptal edilince her yenileme GitHub ayarlarına elle yapıştırma
istiyordu; depo yolu bunu kaldırır (YouTube anahtarı ile aynı düzen, bkz. yt_creds)."""
import os

_DONE = [False]


def stored():
    try:
        from . import storage
        return (storage.load_meta().get("claude_token") or {}).get("token") or ""
    except Exception as e:
        print(f"claude_creds: depo okunamadı ({type(e).__name__}), secret kullanılacak")
        return ""


def apply_env():
    """Depoda yenilenmiş anahtar varsa ortam değişkenine koyar (bir kez). Dönüş: kullanılan kaynak."""
    if _DONE[0]:
        return "env"
    _DONE[0] = True
    t = stored()
    if t:
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = t
        return "depo"
    return "secret" if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") else "yok"


def save(tok):
    """Yeni anahtarı şifreli depoya yazar. Depo şifresizse False (eski yol: secret'a elle yapıştırma)."""
    import datetime as dt
    from . import storage
    if not storage._key():
        return False
    meta = storage.load_meta()
    meta["claude_token"] = {"token": tok, "date": dt.date.today().isoformat()}
    storage.save_meta(meta)
    return True
