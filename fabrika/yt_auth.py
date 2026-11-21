"""YouTube yetkisi (bir kez): Google 'device flow'. Telegram'a bir bağlantı + kod gelir; telefonda aç, kodu gir, hesabı seç.
Onaylanınca refresh token Telegram'a gönderilir -> GitHub secret YT_REFRESH_<HESAP> olarak yapıştır (sonra mesajı sil).
Kullanım: python -m fabrika.yt_auth <hesap>   (env: YT_CLIENT_ID, YT_CLIENT_SECRET, TG_TOKEN, TG_CHAT_ID)"""
import os, sys, time, requests
from . import notify

SCOPE = "https://www.googleapis.com/auth/youtube https://www.googleapis.com/auth/yt-analytics.readonly"   # yükleme + izlenme analizi
SCOPE_MIN = "https://www.googleapis.com/auth/youtube"


def main(account):
    cid, sec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
    d = requests.post("https://oauth2.googleapis.com/device/code", data={"client_id": cid, "scope": SCOPE}, timeout=60)
    if d.status_code != 200:                     # cihaz akışı analiz iznini kabul etmezse yalnızca yükleme izni
        print("analiz izni reddedildi, yalnızca YouTube izni isteniyor:", d.text[:200])
        d = requests.post("https://oauth2.googleapis.com/device/code", data={"client_id": cid, "scope": SCOPE_MIN}, timeout=60)
    d.raise_for_status()
    d = d.json()
    notify.info(f"🔑 YouTube yetkisi ({account})\n1) Aç: {d['verification_url']}\n2) Aşağıdaki kodu gir (dokununca kopyalanır)\n"
                f"3) YouTube kanalının sahibi hesabı seç; 'doğrulanmadı' uyarısında Advanced → Go to Fabrika de ve izin ver.\n(Kod {d['expires_in'] // 60} dk geçerli)")
    notify.code(d["user_code"])
    deadline, wait = time.time() + d["expires_in"], d.get("interval", 5)
    while time.time() < deadline:
        time.sleep(wait)
        r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
            "client_id": cid, "client_secret": sec, "device_code": d["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        j = r.json()
        if "refresh_token" in j:
            notify.info(f"✅ Yetki alındı. GitHub → Settings → Secrets → YT_REFRESH_{account.upper()} değerine aşağıdaki "
                        "satırı yapıştır, sonra bu mesajı SİL:")
            notify.code(j["refresh_token"])
            print("refresh token Telegram'a gönderildi")
            try:
                import datetime as dt
                from . import storage
                meta = storage.load_meta()
                meta.setdefault("yt_auth", {})[account] = dt.date.today().isoformat()
                meta.pop("yt_remind", None)
                storage.save_meta(meta)
            except Exception as e:
                print("tarih kaydedilemedi:", type(e).__name__)
            return
        err = j.get("error")
        if err == "slow_down":
            wait += 5
        elif err not in ("authorization_pending", None):
            notify.info(f"❌ YouTube yetkisi başarısız: {err}")
            sys.exit(f"hata: {err}")
    notify.info("⌛ YouTube yetki kodunun süresi doldu, iş akışını yeniden çalıştır.")
    sys.exit("zaman aşımı")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "demiryolu_yt")
