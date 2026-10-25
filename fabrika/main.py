"""Fabrika: tek pipeline, çok kanal. Komutlar: generate | review | publish"""
import sys, yaml, json, uuid, datetime as dt
from . import ideas, video, storage, notify, publish_yt, publish_tt

TR = dt.timezone(dt.timedelta(hours=3))


def load_channels():
    return yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]


def generate():
    """Her kanal için günlük kota kadar video üret, kuyruğa 'pending' olarak koy."""
    q = storage.load_queue()
    now = dt.datetime.now(TR)
    today = now.date().isoformat()
    for ch in load_channels():
        if now.hour < ch.get("generate_hour", 15):
            continue
        made = sum(1 for i in q if i["channel"] == ch["id"] and i["day"] == today)
        for _ in range(ch["videos_per_day"] - made):
            idea = ideas.make_idea(ch, history=[i["title"] for i in q if i["channel"] == ch["id"]][-50:])
            clip = video.render(ch, idea)                      # -> yerel mp4 yolu
            key = f"videos/{ch['id']}/{uuid.uuid4().hex}.mp4"
            storage.put_file(clip, key)
            item = dict(id=uuid.uuid4().hex[:8], channel=ch["id"], day=today, status="pending",
                        title=idea["title"], caption=idea["caption"], hashtags=idea["hashtags"],
                        video_key=key, created=dt.datetime.now(TR).isoformat())
            q.append(item)
            notify.send_for_review(item, clip)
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
    """Onaylı ve saati gelmiş videoları ilgili platformlara yayınla."""
    q = storage.load_queue()
    chans = {c["id"]: c for c in load_channels()}
    hour = dt.datetime.now(TR).hour
    for it in q:
        ch = chans[it["channel"]]
        if it["status"] != "approved" or hour < min(ch["publish_hours"]):
            continue
        path = storage.get_file(it["video_key"])
        results = {}
        if "youtube" in ch["platforms"]:
            results["youtube"] = publish_yt.upload(ch["platforms"]["youtube"]["account"], path, it)
        if "tiktok" in ch["platforms"]:
            results["tiktok"] = publish_tt.upload(ch["platforms"]["tiktok"]["account"], path, it)
        it["status"], it["results"] = "published", results
        storage.delete_file(it["video_key"])      # depolamayı şişirme
        notify.info(f"Yayınlandı: {it['title']} -> {results}")
    storage.save_queue(q)


if __name__ == "__main__":
    {"generate": generate, "review": review, "publish": publish}[sys.argv[1]]()
