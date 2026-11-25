"""YouTube yetkisi (bir kez): Google 'device flow'. Telegram'a bir bağlantı + kod gelir; telefonda aç, kodu gir, hesabı seç.
Onaylanınca refresh token Telegram'a gönderilir -> GitHub secret YT_REFRESH_<HESAP> olarak yapıştır (sonra mesajı sil).
Kullanım: python -m fabrika.yt_auth <hesap> [--request|--wait]
  (env: YT_CLIENT_ID, YT_CLIENT_SECRET, TG_TOKEN, TG_CHAT_ID)"""
import json, os, sys, time, requests
from . import notify

# Cihaz akışı (TV / Limited Input client) youtube.force-ssl kabul etmez:
# Google 400 invalid_scope: "Invalid device flow scope: .../youtube.force-ssl"
# (2026-11-25 run 45660986555). comments.insert yine force-ssl ister; o izin
# yönlendirmeli (Web/Desktop) OAuth ile alınmalı. youtube.upload eklenmez;
# youtube kapsamı yüklemeyi zaten kapsar.
SCOPE = "https://www.googleapis.com/auth/youtube https://www.googleapis.com/auth/yt-analytics.readonly"
SCOPE_MIN = "https://www.googleapis.com/auth/youtube"
STATE_PATH = os.environ.get("YT_AUTH_STATE", "yt_auth_state.json")


def _request_device(cid, scope):
    return requests.post(
        "https://oauth2.googleapis.com/device/code",
        data={"client_id": cid, "scope": scope},
        timeout=60,
    )


def request_code(account):
    cid = os.environ["YT_CLIENT_ID"]
    d = _request_device(cid, SCOPE)
    if d.status_code != 200:                     # cihaz akışı analiz iznini kabul etmezse yükleme + yorum
        print("analiz izni reddedildi, youtube + force-ssl isteniyor:", d.text[:200])
        d = _request_device(cid, SCOPE_MIN)
    d.raise_for_status()
    d = d.json()
    expires_in = int(d["expires_in"])
    url = d["verification_url"]
    code = d["user_code"]
    combined = url
    if "user_code=" not in url:
        sep = "&" if "?" in url else "?"
        combined = f"{url}{sep}user_code={code}"
    notify.info(
        f"🔑 YouTube yetkisi ({account})\n"
        f"1) Aç: {combined}\n"
        f"2) İstenirse kodu gir (dokununca kopyalanır)\n"
        f"3) PromptLab (@PromptLabt) kanalının sahibi Google hesabını seç; "
        f"'doğrulanmadı' uyarısında Advanced → Go to Fabrika (veya uygulama adı) de ve izin ver.\n"
        f"(Kod {expires_in // 60} dk geçerli; yorum izni youtube.force-ssl dahil)"
    )
    notify.code(code)
    payload = {
        "account": account,
        "device_code": d["device_code"],
        "interval": d.get("interval", 5),
        "expires_at": time.time() + expires_in,
        "verification_url": url,
        "user_code": code,
        "combined_url": combined,
    }
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## YouTube yetkisi ({account})\n\n")
            f.write(f"- Aç: {combined}\n")
            f.write(f"- Kod: `{code}`\n")
            f.write(f"- Süre: {expires_in // 60} dk\n")
            f.write("\nKanal: PromptLab (@PromptLabt). Refresh token buraya yazılmaz.\n")
    print(f"CONSENT_URL={combined}", flush=True)
    print(f"USER_CODE={code}", flush=True)
    print(f"VERIFICATION_URL={url}", flush=True)
    print(f"EXPIRES_IN={expires_in}", flush=True)


def wait_for_token(account=None):
    cid, sec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
    if not os.path.exists(STATE_PATH):
        sys.exit("yt_auth: önce --request çalıştırın")
    with open(STATE_PATH, encoding="utf-8") as f:
        st = json.load(f)
    account = account or st.get("account") or "demiryolu_yt"
    deadline, wait = st["expires_at"], int(st.get("interval") or 5)
    while time.time() < deadline:
        time.sleep(wait)
        r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
            "client_id": cid, "client_secret": sec, "device_code": st["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        j = r.json()
        if "refresh_token" in j:
            notify.info(f"✅ Yetki alındı. GitHub → Settings → Secrets → YT_REFRESH_{account.upper()} değerine aşağıdaki "
                        "satırı yapıştır, sonra bu mesajı SİL:")
            notify.code(j["refresh_token"])
            print("refresh token Telegram'a gönderildi", flush=True)
            try:
                os.remove(STATE_PATH)
            except OSError:
                pass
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


def main(account, mode=None):
    if mode == "--request":
        request_code(account)
    elif mode == "--wait":
        wait_for_token(account)
    else:
        request_code(account)
        wait_for_token(account)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a]
    mode = next((a for a in args if a in ("--request", "--wait")), None)
    account = next((a for a in args if not a.startswith("-")), "demiryolu_yt")
    main(account, mode)
