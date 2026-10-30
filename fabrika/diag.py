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
