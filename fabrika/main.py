"""Fabrika: tek pipeline, çok kanal. Komutlar: generate | review | publish"""
import os, sys, yaml, json, uuid, datetime as dt
from . import ideas, video, storage, notify, publish_yt, publish_tt

TR = dt.timezone(dt.timedelta(hours=3))


def load_channels():
    return yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]


def missing_settings(chans=None):
    """Yalnızca üretilecek kanalların motoruna göre gereken ayarlar (blueprint için FAL gerekmez)."""
    miss = []
    if not (os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")):
        miss.append("CLAUDE_CODE_OAUTH_TOKEN (Secrets) veya ANTHROPIC_API_KEY")
    if any(c["video"].get("engine", "blueprint") == "ai" for c in (chans or [])):
        if not os.environ.get("FAL_KEY"):
            miss.append("FAL_KEY (Secrets)")
        if not os.environ.get("FAL_VIDEO_MODEL"):
            miss.append("FAL_VIDEO_MODEL (Variables)")
    return miss


MAX_FAILS_PER_DAY = 2     # kanal başına günlük başarısız deneme sınırı (fal bakiyesini korur)


def generate():
    """Her kanal için günlük kota kadar video üret. Her adım hemen kaydedilir:
    video üretildikten sonra bir şey patlarsa aynı video için tekrar ödeme yapılmaz."""
    q = storage.load_queue()
    meta = storage.load_meta()
    now = dt.datetime.now(TR)
    today = now.date().isoformat()
    due = [c for c in load_channels() if now.hour >= c.get("generate_hour", 15)
           and sum(1 for i in q if i["channel"] == c["id"] and i["day"] == today) < c["videos_per_day"]]
    missing = missing_settings(due)
    if due and missing:
        print("Eksik ayar:", ", ".join(missing))
        if meta.get("missing_notice") != today:          # günde bir kez telefona haber ver
            notify.info("⚠️ Fabrika video üretemiyor, GitHub'da şu ayarlar eksik:\n- " + "\n- ".join(missing)
                        + "\nEkleyince otomatik devam eder.")
            meta["missing_notice"] = today
            storage.save_meta(meta)
        return
    for ch in load_channels():
        if now.hour < ch.get("generate_hour", 15):
            continue
        # Daha önce üretilip Telegram'a gönderilememiş videoları tekrar göndermeyi dene
        for it in q:
            if it["channel"] == ch["id"] and it["status"] == "pending" and not it.get("notified"):
                notify.send_for_review(it, storage.get_file(it["video_key"]))
                it["notified"] = True
                storage.save_queue(q)
        made = sum(1 for i in q if i["channel"] == ch["id"] and i["day"] == today)
        fkey = f"{today}:{ch['id']}"
        for _ in range(ch["videos_per_day"] - made):
            if meta.get("fails", {}).get(fkey, 0) >= MAX_FAILS_PER_DAY:
                print(f"[{ch['id']}] bugün {MAX_FAILS_PER_DAY} başarısız deneme oldu, durduruldu")
                break
            idea = ideas.make_idea(ch, history=[i["title"] for i in q if i["channel"] == ch["id"]][-50:])
            try:
                clip = video.render(ch, idea)                  # ücretli adım: yalnızca bunun hatalarını say
            except Exception:
                meta.setdefault("fails", {})[fkey] = meta.get("fails", {}).get(fkey, 0) + 1
                storage.save_meta(meta)
                raise
            key = f"videos/{ch['id']}/{uuid.uuid4().hex}.mp4"
            storage.put_file(clip, key)
            item = dict(id=uuid.uuid4().hex[:8], channel=ch["id"], day=today, status="pending", notified=False,
                        title=idea["title"], caption=idea["caption"], hashtags=idea["hashtags"],
                        claims=idea.get("claims", []), fallback=idea.get("fallback", False),
                        video_key=key, created=dt.datetime.now(TR).isoformat())
            q.append(item)
            storage.save_queue(q)                              # önce kaydet, sonra bildir
            notify.send_for_review(item, clip)
            item["notified"] = True
            storage.save_queue(q)


def review():
    """Telegram'dan gelen onay/red cevaplarını kuyruğa işle."""
    q = storage.load_queue()
    for item_id, decision in notify.poll_decisions():
        for it in q:
            if it["id"] == item_id and it["status"] == "pending":
                it["status"] = "approved" if decision == "ok" else "rejected"
                if it["status"] == "rejected":
                    storage.delete_file(it["video_key"])
    storage.save_queue(q)


def publish():
    """Onaylı ve saati gelmiş videoları yayınla. Platform başına ilerler; kimlik bilgisi eksik
    platform atlanır (video onaylı kalır, bilgi eklenince yayınlanır), hata diğer platformu durdurmaz."""
    q = storage.load_queue()
    chans = {c["id"]: c for c in load_channels()}
    hour = dt.datetime.now(TR).hour
    plats = (("youtube", publish_yt, "YT_REFRESH_"), ("tiktok", publish_tt, "TT_REFRESH_"))
    for it in q:
        ch = chans[it["channel"]]
        if it["status"] != "approved" or hour < min(ch["publish_hours"]):
            continue
        results = it.setdefault("results", {})
        path, skipped = None, []
        for name, mod, prefix in plats:
            if name not in ch["platforms"] or name in results:
                continue
            acct = ch["platforms"][name]["account"]
            if not os.environ.get(prefix + acct.upper()):
                skipped.append(f"{name} ({prefix}{acct.upper()})")
                continue
            try:
                path = path or storage.get_file(it["video_key"])
                results[name] = mod.upload(acct, path, it)
                notify.info(f"Yayınlandı [{name}]: {it['title']} -> {results[name]}")
            except Exception as e:
                notify.info(f"⚠️ {name} yüklemesi başarısız ({it['title']}): {type(e).__name__}")
                print(f"{name} hata: {e!r}")
        if skipped and not it.get("skip_notified"):
            notify.info(f"ℹ️ '{it['title']}' onaylandı ama şu platformlar için kimlik bilgisi eksik, atlandı: "
                        + ", ".join(skipped))
            it["skip_notified"] = True
        if all(n in results for n, _, _ in plats if n in ch["platforms"]):
            it["status"] = "published"
            storage.delete_file(it["video_key"])          # depolamayı şişirme
        storage.save_queue(q)
    storage.save_queue(q)


if __name__ == "__main__":
    {"generate": generate, "review": review, "publish": publish}[sys.argv[1]]()
