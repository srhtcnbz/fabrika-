"""YouTube yetkisi. İki yol:
1) Cihaz akışı (TV türü OAuth istemcisi): Telegram'a bağlantı + kod gelir; telefonda aç, kodu gir, hesabı seç.
2) Bağlantı akışı (cihaz akışı reddedilirse, masaüstü türü istemci): Telegram'a tek bağlantı gelir; izin verince tarayıcı
   açılamayan bir 127.0.0.1 sayfasına gider. O sayfanın ADRESİNİ kopyalayıp bota göndermek yeter (main.review yakalar,
   bu iş akışını code ile yeniden çalıştırır).
Alınan refresh token şifreli depoya (meta["yt_refresh"]) yazılır; GitHub secret'ına elle yapıştırmak gerekmez.
Kullanım: python -m fabrika.yt_auth <hesap> [code]   (env: YT_CLIENT_ID, YT_CLIENT_SECRET, TG_TOKEN, TG_CHAT_ID, STATE_KEY)"""
import os, sys, time, urllib.parse, requests
from . import notify

SCOPE = "https://www.googleapis.com/auth/youtube https://www.googleapis.com/auth/yt-analytics.readonly"   # yükleme + izlenme analizi
SCOPE_MIN = "https://www.googleapis.com/auth/youtube"
REDIRECT = "http://127.0.0.1:8765/"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def _save(account, tok):
    """Token'ı şifreli depoya yaz. Depo şifresizse (STATE_KEY yok) eski yol: Telegram'a gönder, secret'a elle yapıştırılır."""
    import datetime as dt
    from . import storage
    if not storage._key():
        notify.info(f"✅ Yetki alındı. GitHub → Settings → Secrets → YT_REFRESH_{account.upper()} değerine aşağıdaki satırı yapıştır, sonra bu mesajı SİL:")
        notify.code(tok)
        return
    meta = storage.load_meta()
    meta.setdefault("yt_refresh", {})[account] = tok
    meta.setdefault("yt_auth", {})[account] = dt.date.today().isoformat()
    meta.pop("yt_remind", None)
    meta.pop("yt_auth_wait", None)
    storage.save_meta(meta)
    notify.info("✅ YouTube bağlantısı yenilendi. Başka bir şey yapmana gerek yok; bekleyen videolar sıradaki çalışmada yüklenecek.")
    print("refresh token depoya yazıldı")


def link_url(cid, scope=SCOPE):
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": scope,
        "access_type": "offline", "prompt": "consent"})


def code_from(text):
    """Kullanıcının bota yapıştırdığı adresten (ya da çıplak koddan) yetki kodunu çıkar; yoksa None."""
    text = (text or "").strip()
    if "code=" in text:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(text if "://" in text else "http://x/?" + text.split("?")[-1]).query)
        return (q.get("code") or [None])[0]
    return text if text.startswith("4/") and " " not in text else None


def exchange(account, code):
    cid, sec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
    j = requests.post(TOKEN_URL, timeout=60, data={"client_id": cid, "client_secret": sec, "code": code,
                                                   "grant_type": "authorization_code", "redirect_uri": REDIRECT}).json()
    if "refresh_token" not in j:
        notify.info(f"❌ YouTube yetkisi tamamlanamadı: {j.get('error')} {str(j.get('error_description', ''))[:120]}. /youtube yazıp baştan dene; "
                    "adres birkaç dakika içinde gönderilmeli ve yalnızca bir kez kullanılabilir.")
        sys.exit(f"hata: {j.get('error')} | {str(j.get('error_description', ''))[:120]} | kod uzunluğu {len(code)}")
    _save(account, j["refresh_token"])


def _link_flow(account, cid, why):
    """Cihaz akışı yoksa: izin bağlantısı gönder, kullanıcı dönen adresi bota yapıştırır."""
    url = link_url(cid)
    try:                                            # istemci 'web' türündeyse Google daha girişten önce hata sayfası gösterir
        pre = requests.get(url, timeout=60)
        if "redirect_uri_mismatch" in pre.text or "redirect_uri_mismatch" in pre.url:
            notify.info("❌ YouTube yetkisi: GitHub'daki YT_CLIENT_ID bir 'Web application' istemcisi; bu akışla çalışmaz.\n"
                        "Google Cloud Console → APIs & Services → Credentials → Create credentials → OAuth client ID → "
                        "'TVs and Limited Input devices' oluştur; ID ve secret'ı YT_CLIENT_ID / YT_CLIENT_SECRET olarak GitHub'a yaz, sonra /youtube.")
            sys.exit("istemci türü web")
    except requests.RequestException as e:
        print("ön kontrol atlandı:", type(e).__name__)
    try:
        from . import storage
        meta = storage.load_meta()
        meta["yt_auth_wait"] = {"account": account, "t": int(time.time())}
        storage.save_meta(meta)
    except Exception as e:
        print("bekleme kaydı yazılamadı:", type(e).__name__)
    notify.info(f"🔑 YouTube yetkisi ({account})\n1) Aşağıdaki bağlantıyı aç, kanalın sahibi Google hesabını seç.\n"
                "2) 'Google bu uygulamayı doğrulamadı' çıkarsa Gelişmiş → Fabrika'ya git de ve TÜM izinleri işaretleyip Devam et.\n"
                "3) Sonunda 'Bu siteye ulaşılamıyor' (127.0.0.1) sayfası açılacak: BU NORMAL. Adres çubuğundaki adresin TAMAMINI kopyala "
                "ve buraya, bana gönder. 25 dakika boyunca bekliyorum; Google kodu birkaç dakikada geçersiz olur, o yüzden izin verir vermez gönder.\n"
                "İpucu: bağlantıya basılı tutup Chrome'da YENİ sekmede aç; eski 127.0.0.1 sekmesinin adresini kopyalama.")
    notify.info(url)
    print("bağlantı akışı başlatıldı (", why, ")")
    code = wait_code(time.time() - 5)
    if code:
        exchange(account, code)


def wait_code(since, minutes=25, sleep=5):   # 11 Ara: 9 dk yetmedi (bağlantı 20:31, adres ~20:45 geldi, bot 30 dk turu bekledi)
    """Bağlantıdan sonra bota yapıştırılan adresi BEKLE ve hemen işle. 3 Ara: bot mesajları yarım saatte bir işlediği için Google'ın
    birkaç dakikalık kodu hep geçersiz oluyordu. Webhook canlıysa getUpdates çalışmaz (409): o zaman beklemeden çık, review() yakalar.
    Offset ilerletilmez (diğer mesajlar review'a kalsın); kullanılan kod meta'ya yazılır ki review() ikinci kez denemesin."""
    try:
        if notify.webhook_mode():
            return None
    except Exception:
        pass
    end = time.time() + minutes * 60
    while time.time() < end:
        try:
            j = requests.get(f"{notify.API}/getUpdates", params={"timeout": 0}, timeout=60).json()
        except requests.RequestException:
            j = {}
        if j.get("error_code") == 409:
            return None
        for u in j.get("result", []):
            m = u.get("message") or {}
            if str((m.get("chat") or {}).get("id")) != str(notify.chat()) or m.get("date", 0) < since:
                continue
            code = code_from(m.get("text"))
            if code:
                try:
                    from . import storage
                    meta = storage.load_meta()
                    meta["yt_code_used"] = code[-16:]
                    storage.save_meta(meta)
                except Exception as e:
                    print("kod kaydı yazılamadı:", type(e).__name__)
                print("kod alındı, değiştiriliyor")
                return code
        time.sleep(sleep)
    print("kod beklenirken süre doldu; adres sonra gönderilirse review() işler")
    return None


def main(account, code=None):
    if code:
        return exchange(account, code)
    cid, sec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
    d = requests.post("https://oauth2.googleapis.com/device/code", data={"client_id": cid, "scope": SCOPE}, timeout=60)
    if d.status_code != 200:                     # cihaz akışı analiz iznini kabul etmezse yalnızca yükleme izni
        print("analiz izni reddedildi, yalnızca YouTube izni isteniyor:", d.text[:200])
        d = requests.post("https://oauth2.googleapis.com/device/code", data={"client_id": cid, "scope": SCOPE_MIN}, timeout=60)
    if d.status_code != 200:                     # 3 Ara 2026: 'invalid_client: Invalid client type' -> istemci TV türü değil; bağlantı akışına geç
        return _link_flow(account, cid, d.text[:120].replace("\n", " "))
    d = d.json()
    notify.info(f"🔑 YouTube yetkisi ({account})\n1) Aç: {d['verification_url']}\n2) Aşağıdaki kodu gir (dokununca kopyalanır)\n"
                f"3) YouTube kanalının sahibi hesabı seç; 'doğrulanmadı' uyarısında Advanced → Go to Fabrika de ve izin ver.\n(Kod {d['expires_in'] // 60} dk geçerli)")
    notify.code(d["user_code"])
    deadline, wait = time.time() + d["expires_in"], d.get("interval", 5)
    while time.time() < deadline:
        time.sleep(wait)
        j = requests.post(TOKEN_URL, timeout=60, data={
            "client_id": cid, "client_secret": sec, "device_code": d["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}).json()
        if "refresh_token" in j:
            return _save(account, j["refresh_token"])
        err = j.get("error")
        if err == "slow_down":
            wait += 5
        elif err not in ("authorization_pending", None):
            notify.info(f"❌ YouTube yetkisi başarısız: {err}")
            sys.exit(f"hata: {err}")
    notify.info("⌛ YouTube yetki kodunun süresi doldu, /youtube yazıp yeniden dene.")
    sys.exit("zaman aşımı")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else "demiryolu_yt", (sys.argv[2] if len(sys.argv) > 2 else "") or None)
