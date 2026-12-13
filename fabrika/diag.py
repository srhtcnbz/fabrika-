"""Telegram tanısı: bot kimliği, webhook, bekleyen mesajlar (sohbet numaraları maskeli), test mesajı.
Mesajları okundu işaretlemez. Sonuç 'logs' release'ine diag.txt olarak yüklenir (anahtarlar yazılmaz)."""
import os, json, subprocess, requests

T, C = os.environ.get("TG_TOKEN", ""), os.environ.get("TG_CHAT_ID", "")
A = f"https://api.telegram.org/bot{T}"
mask = lambda x: ("…" + str(x)[-3:]) if x else "(boş)"
out = [f"TG_TOKEN dolu mu: {bool(T)} (uzunluk {len(T)})", f"TG_CHAT_ID: {mask(C)} (uzunluk {len(C)})"]
try:
    me = requests.get(f"{A}/getMe", timeout=30).json()
    out.append(f"getMe: ok={me.get('ok')} bot=@{me.get('result', {}).get('username')} ad={me.get('result', {}).get('first_name')} {me.get('description', '')}")
    wh = requests.get(f"{A}/getWebhookInfo", timeout=30).json().get("result", {})
    out.append(f"webhook: url_var={bool(wh.get('url'))} bekleyen={wh.get('pending_update_count')} son_hata={wh.get('last_error_message')}")
    up = requests.get(f"{A}/getUpdates", params={"timeout": 0}, timeout=30).json()
    out.append(f"getUpdates: ok={up.get('ok')} hata={up.get('description')} adet={len(up.get('result', []))}")
    for u in up.get("result", [])[-10:]:
        m = u.get("message") or u.get("callback_query", {}).get("message") or {}
        out.append(f"  - sohbet={mask(m.get('chat', {}).get('id'))} tür={m.get('chat', {}).get('type')} eşleşiyor={str(m.get('chat', {}).get('id')) == C} metin={(m.get('text') or '')[:12]!r}")
    s = requests.post(f"{A}/sendMessage", json={"chat_id": C, "text": "🔧 Fabrika tanı mesajı: bunu görüyorsan bot ve sohbet doğru."}, timeout=30).json()
    out.append(f"test mesajı: ok={s.get('ok')} hata={s.get('description')}")
except Exception as e:
    out.append(f"istisna: {type(e).__name__}")
txt = "\n".join(out).replace(T, "***") if T else "\n".join(out)
print(txt)
open("diag.txt", "w").write(txt)
repo = os.environ["GITHUB_REPOSITORY"]
if subprocess.run(["gh", "release", "view", "logs", "-R", repo], capture_output=True).returncode:
    subprocess.run(["gh", "release", "create", "logs", "-R", repo, "--title", "logs", "--notes", "tanı"])
subprocess.run(["gh", "release", "upload", "logs", "diag.txt", "-R", repo, "--clobber"], check=True)

# YouTube: hangi kanala bağlı? (yükleme yapmaz)
try:
    import yaml
    from . import yt_creds                     # 11 Ara: yükleme gibi önce şifreli depodaki (/youtube ile yenilenen) token; eski secret'ı okuyup yanlış alarm veriyordu
    from googleapiclient.discovery import build
    accts = [c["platforms"]["youtube"]["account"] for c in yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]
             if "youtube" in c.get("platforms", {})]
    parts = []
    for a in accts:                            # 13 Ara: her kanalın tokenı DOĞRU kanala mı bağlı (İngilizce kanal eklendi)
        try:
            if not yt_creds.token(a):
                parts.append(f"⬜ {a}: yetki yok")
                continue
            ch = build("youtube", "v3", credentials=yt_creds.creds(a), cache_discovery=False).channels().list(part="snippet,statistics", mine=True).execute()
            names = [f"{c['snippet']['title']} ({c['statistics'].get('subscriberCount', '?')} abone)" for c in ch.get("items", [])]
            parts.append(f"✅ {a} -> " + (", ".join(names) or "bu hesapta kanal yok!"))
        except Exception as e:
            parts.append(f"❌ {a}: {type(e).__name__} {str(e)[:120]}")
    msg = "YouTube bağlantıları:\n" + "\n".join(parts)
except Exception as e:
    msg = f"❌ YouTube bağlantı hatası: {type(e).__name__} {str(e)[:150]}"
print(msg)
if T and (C or os.environ.get("GITHUB_REPOSITORY")):
    try:
        from fabrika import notify
        notify.info(msg)
    except Exception:
        pass

# Claude (fikir üretimi) gerçekten cevap veriyor mu?
try:
    from . import ideas
    print("✅ Claude cevap verdi:", ideas._ask("Sadece OK yaz.").strip()[:40])
except Exception as e:
    print("❌ Claude çalışmıyor:", type(e).__name__, str(e)[:300])
