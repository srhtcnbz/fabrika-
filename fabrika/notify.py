"""Telegram bot: onay kuyruğu. Her video için ✅/❌ butonu gönderilir."""
import os, json, time, requests

TOKEN = os.environ.get("TG_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"
_chat = os.environ.get("TG_CHAT_ID", "")


def chat():
    """TG_CHAT_ID secret'ı yoksa: bota ilk özel mesajı atan sohbet kaydedilir (state/meta.json) ve kilitlenir."""
    global _chat
    if not _chat:
        from . import storage
        _chat = str(storage.load_meta().get("tg_chat", ""))
    return _chat


def _claim(chat_id):
    global _chat
    from . import storage
    meta = storage.load_meta()
    if meta.get("tg_chat"):
        _chat = str(meta["tg_chat"])
        return
    meta["tg_chat"] = _chat = str(chat_id)
    storage.save_meta(meta)
    info("✅ Bu sohbet Fabrika'nın sahibi olarak kaydedildi. Komutlar için /yardim yaz.")


def _send(payload):
    """sendMessage; başarıysa True. Hatada kısa satır basar (token/sohbet no yok)."""
    import time
    r = None
    for k in range(3):                      # 13 Ara: yetki bağlantısı tek ConnectionError yüzünden hiç gitmedi; ağ hatasında yeniden dene
        try:
            r = requests.post(f"{API}/sendMessage", json=payload, timeout=60)
            break
        except requests.RequestException as e:
            print("telegram sendMessage hata:", type(e).__name__, f"(deneme {k + 1}/3)", flush=True)
            time.sleep(3 * (k + 1))
    if r is None:
        return False
    if r.status_code >= 400:
        print("telegram sendMessage hata:", r.status_code, flush=True)
        return False
    return True


def code(text):
    """Dokununca kopyalanan tek parça metin (kod/anahtar) gönderir."""
    import html
    if not (TOKEN and chat()):
        return False
    return _send({"chat_id": chat(), "text": f"<code>{html.escape(text)}</code>", "parse_mode": "HTML"})


def info(text):
    if not (TOKEN and chat()):
        print("Telegram ayarlı değil, mesaj gönderilmedi:", text[:80])
        return False
    return _send({"chat_id": chat(), "text": text})


QUIET = os.environ.get("FABRIKA_TG_QUIET", "1").strip().lower() not in ("0", "false", "no")


def digest(line):
    """Sessiz mod: rutin bilgi anında gönderilmez, günlük rapora eklenmek üzere meta["digest"]'e yazılır."""
    try:
        from . import storage
        meta = storage.load_meta()
        meta["digest"] = (meta.get("digest") or [])[-30:] + [line]
        storage.save_meta(meta)
    except Exception as e:
        print("özet kaydedilemedi:", type(e).__name__)


def take_digest(meta):
    """Günlük rapor için birikmiş satırları al ve temizle (meta'yı çağıran kaydeder)."""
    return meta.pop("digest", None) or []


def send_for_review(item, video_path, auto=False, label=None):
    """Videoyu doğrudan Telegram'a yükler (≤50 MB); ✅/❌ butonları altında çıkar. auto=True: buton yok, yalnızca bilgi."""
    kb = {"inline_keyboard": [[{"text": "✅ Onayla", "callback_data": f"ok:{item['id']}"},
                               {"text": "❌ Reddet", "callback_data": f"no:{item['id']}"}]]}
    sc = item.get("score")
    if auto and not label and QUIET:                      # sessiz mod: otomatik yayına giden video gönderilmez, günlük özete yazılır
        digest(f"🤖 Üretildi: {item['title'][:60]}" + (f" ⭐{sc}/10" if sc else "")
               + (f", ses farkı {item['ses_farki_db']} dB" if item.get("ses_farki_db") is not None else ""))
        return
    head = (label or ("🤖 Otomatik yayına gidiyor" if auto else "")) + (
        f"  ⭐ {sc}/10" + (f" (önceki {item['prev_score']}/10)" if item.get("prev_score") else "") if sc else "")
    cap = (head.strip() + "\n" if head.strip() else "") + f"[{item['channel']}] {item['title']}\n\n{item['caption']}\n{' '.join(item['hashtags'])}"[:1000]
    for k in range(3):                                    # 24 Ara: tek yükleme kesintisi bütün işi düşürüyordu
        try:
            with open(video_path, "rb") as f:
                r = requests.post(f"{API}/sendVideo", data={"chat_id": chat(), "caption": cap, **({} if auto else {"reply_markup": json.dumps(kb)})},
                                  files={"video": f}, timeout=300)
            break
        except requests.RequestException as e:
            print("telegram sendVideo hata:", type(e).__name__, f"(deneme {k + 1}/3)", flush=True)
            if k == 2:
                raise
            time.sleep(5 * (k + 1))
    r.raise_for_status()
    extra = []
    if item.get("fallback"):
        extra.append("ℹ️ Sahne çizimi doğrulanamadı, basit şablon kullanıldı.")
    if item.get("fact_fixes"):
        extra.append("📚 Bilgi doğrulaması düzeltti:\n- " + "\n- ".join(item["fact_fixes"]))
    if item.get("fixes"):
        extra.append("🔧 Öz denetim düzeltti:\n- " + "\n- ".join(item["fixes"]))
    if item.get("claims"):
        extra.append(("🔎 Videodaki iddialar:" if auto else "🔎 Onaylamadan önce kontrol et (videodaki iddialar):") + "\n- " + "\n- ".join(item["claims"]))
    if extra:
        info("\n\n".join(extra)[:3900])


def set_commands(cmds):
    try:
        requests.post(f"{API}/setMyCommands", json={"commands": [{"command": c, "description": d} for c, d in cmds]}, timeout=60)
    except Exception:
        pass


VIDEOS = []   # bota iletilen videolar: kanala yüklenmek üzere (ör. beğenilen test videosu)


def download(file_id, path):
    """Bota gönderilen/iletilen bir dosyayı indir (Telegram bot sınırı 20 MB)."""
    j = requests.get(f"{API}/getFile", params={"file_id": file_id}, timeout=60).json()
    if not j.get("ok"):
        raise RuntimeError(j.get("description", "getFile hatası"))
    r = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{j['result']['file_path']}", timeout=300)
    r.raise_for_status()
    open(path, "wb").write(r.content)
    return path


def webhook_mode():
    """FABRIKA_TELEGRAM_WEBHOOK=1/true/yes: Cloudflare Worker webhook'u canlı; getUpdates ve deleteWebhook'a dokunma."""
    return os.environ.get("FABRIKA_TELEGRAM_WEBHOOK", "").strip().lower() in ("1", "true", "yes")


def _event_update():
    """Worker'ın gönderdiği Telegram güncellemesi iş akışı olay dosyasından okunur (env'e konmaz:
    Actions günlüğü env değerlerini açık yazar, repo public olunca mesajlar görünürdü)."""
    try:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            return str((json.load(f).get("inputs") or {}).get("telegram_update") or "")
    except Exception:
        return ""


def _env_updates(raw):
    """TELEGRAM_UPDATE: tek update nesnesi ya da {"result":[...]} / liste. Bozuksa boş döner."""
    try:
        j = json.loads(raw)
    except ValueError:
        print("TELEGRAM_UPDATE geçerli JSON değil, atlandı")
        return []
    if isinstance(j, dict) and "result" in j:
        j = j["result"]
    if isinstance(j, dict):
        j = [j]
    return [u for u in j if isinstance(u, dict)] if isinstance(j, list) else []


def poll():
    """Telegram güncellemeleri: (onay/red kararları, komutlar, notlar). Komutlar yalnızca TG_CHAT_ID sohbetinden kabul edilir.
    TELEGRAM_UPDATE doluysa (Worker webhook'u) yalnızca onu işler: getUpdates/deleteWebhook/offset yok, Worker zaten tüketti."""
    raw = (os.environ.get("TELEGRAM_UPDATE") or _event_update()).strip()
    if raw:
        return _handle_updates(_env_updates(raw))
    if webhook_mode():                                   # webhook canlı: getUpdates 409 verir; yeni güncelleme yalnızca Worker'dan gelir
        return [], [], []
    j = requests.get(f"{API}/getUpdates", params={"timeout": 0}, timeout=60).json()
    if not j.get("ok") and j.get("error_code") == 409:   # eski bir sistemin bıraktığı webhook okumayı engelliyor
        print("Telegram webhook kaldırılıyor (eski sistemden kalmış)")
        requests.post(f"{API}/deleteWebhook", timeout=60)
        j = requests.get(f"{API}/getUpdates", params={"timeout": 0}, timeout=60).json()
    if not j.get("ok"):
        print("Telegram getUpdates hata:", j.get("error_code"), j.get("description"))
    r = j.get("result", [])
    res = _handle_updates(r)
    if r:
        requests.get(f"{API}/getUpdates", params={"offset": r[-1]["update_id"] + 1}, timeout=60)
    return res


def _handle_updates(r):
    """Update listesini (getUpdates sonucu ya da webhook'tan tek update) işle: (kararlar, komutlar, notlar)."""
    out, cmds, texts = [], [], []
    for u in r:
        cb = u.get("callback_query")
        if cb:
            d, i = cb["data"].split(":")
            out.append((i, d))
            requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": cb["id"], "text": "Kaydedildi"}, timeout=60)
        msg = u.get("message") or {}
        txt = (msg.get("text") or "").strip()
        cid = msg.get("chat", {}).get("id")
        vid = msg.get("video") or msg.get("document")
        if vid and str(cid) == chat() and (msg.get("video") or str(vid.get("mime_type", "")).startswith("video")):
            VIDEOS.append({"file_id": vid["file_id"], "size": vid.get("file_size", 0), "caption": msg.get("caption") or ""})
        if txt.startswith("/") and not chat() and msg.get("chat", {}).get("type") == "private":
            _claim(cid)
        if txt.startswith("/") and str(cid) == chat():
            cmds.append(txt.split()[0][1:].split("@")[0].lower())
        elif txt and str(cid) == chat():
            texts.append(txt)
    return out, cmds, texts


def poll_decisions():
    return poll()[0]


def audio(path, caption=""):
    if not (TOKEN and chat()):
        return
    with open(path, "rb") as f:
        requests.post(f"{API}/sendAudio", data={"chat_id": chat(), "caption": caption[:1000]}, files={"audio": f}, timeout=120).raise_for_status()
