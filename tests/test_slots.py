import datetime as dt
from fabrika.main import slot_open, TR

CH = {"id": "k", "publish_slots": ["12:30", "15:00", "18:00", "20:00", "22:00"], "slots_from": "2026-12-01"}

def _at(h, m, day=1):
    return dt.datetime(2026, 12, day, h, m, tzinfo=TR)

def _pub(n, day="2026-12-01"):
    return [dict(channel="k", published_at=f"{day}T13:00:00+03:00") for _ in range(n)]

def test_before_first_slot_waits():
    assert not slot_open(CH, [], {}, _at(11, 30))

def test_one_per_slot():
    assert slot_open(CH, _pub(0), {}, _at(12, 40))
    assert not slot_open(CH, _pub(1), {}, _at(14, 0))
    assert slot_open(CH, _pub(1), {}, _at(15, 5))

def test_late_catch_up_and_cap():
    assert slot_open(CH, _pub(2), {}, _at(20, 10))
    assert not slot_open(CH, _pub(5), {}, _at(23, 0))

def test_yesterday_not_counted_and_start_date():
    assert slot_open(CH, _pub(5, "2026-11-30"), {}, _at(12, 31))
    assert slot_open(CH, [], {}, dt.datetime(2026, 11, 30, 9, 0, tzinfo=TR))

def test_vitrin_and_no_slots_immediate():
    assert slot_open(CH, [], {"vitrin": True}, _at(9, 0))
    assert slot_open({"id": "k"}, [], {}, _at(9, 0))


def test_mascot_ab():
    from fabrika.main import mascot_off
    ch = {"mascot_test_until": "2026-12-03"}
    assert [mascot_off(ch, n, "2026-12-01") for n in range(4)] == [False, True, False, True]
    assert not mascot_off(ch, 1, "2026-12-04") and mascot_off(ch, 1, "2026-12-03")
    assert not mascot_off({}, 1, "2026-12-01")


def test_slots_inside_trigger_window():
    """Tetikleyici (Cloudflare Worker) 20:30 TR'den sonra çalışmıyor: daha geç slot hiç yayınlanmaz."""
    import yaml
    for ch in yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]:
        assert all("10:00" <= s <= "20:30" for s in ch.get("publish_slots") or [])


def test_low_videos_do_not_use_daily_quota():
    from fabrika.main import made_today
    ch = {"id": "k"}
    q = [dict(channel="k", day="d", status="approved")] * 3 + [dict(channel="k", day="d", status="pending", low=True)] * 2
    assert made_today(q, ch, "d") == 3
    q += [dict(channel="k", day="d", status="pending", low=True)] * 2          # en fazla 2 telafi
    assert made_today(q, ch, "d") == 5
    assert made_today([dict(channel="k", day="d", status="published", low=True)], ch, "d") == 1   # elle onaylanıp yayınlandıysa sayılır


def test_low_video_keeps_channel_due():
    """14 ve 17 Ara: 5 videodan biri 3-4/10 alıp yayınlanmadı, kanal yine de "kota doldu" sayıldı ve gün 4 videoyla kapandı.
    _due düşük puanlı videoyu kotadan düşmeli (en fazla LOW_EXTRA), yoksa generate hiç çalışmaz."""
    import datetime as dt
    from unittest import mock
    from fabrika import main
    chans = [{"id": "k", "generate_hour": 11, "videos_per_day": 5}]
    now = dt.datetime(2026, 12, 17, 15, 30, tzinfo=main.TR)
    day = now.date().isoformat()
    ok = [dict(channel="k", day=day, status="published")]
    low = [dict(channel="k", day=day, status="pending", low=True)]
    with mock.patch.object(main, "load_channels", return_value=chans):
        due = lambda q: [c["id"] for c in main._due(q, now, False)[0]]
        assert due(ok * 4 + low) == ["k"]                       # 4 yayınlanan + 1 düşük: bir video daha üret
        assert due(ok * 5) == []                                # 5 yayınlanabilir video: gün tamam
        assert due(ok * 5 + low) == []
        assert due(ok * 3 + low * 2) == ["k"]
        assert due(ok * 3 + low * (2 + main.LOW_EXTRA)) == []   # telafi sınırı: sonsuz deneme yok
        assert due(ok * 4 + [dict(channel="k", day=day, status="published", low=True)]) == []   # elle onaylanan düşük video sayılır


def test_primitive_3d_scenes_detected():
    from fabrika import ideas
    sc = [{"type": "hook", "objects": [{"k": "planet", "preset": "earth"}]},
          {"type": "s3d", "objects": [{"k": "box"}, {"k": "cone"}]},
          {"type": "illus", "prompt": "a camel"},
          {"type": "s3d", "objects": [{"k": "planet"}, {"k": "orbitline"}]},
          {"type": "outro", "objects": [{"k": "sphere"}]}]
    assert ideas.primitive_scenes(sc) == [2, 5]
    assert ideas.primitive_scenes(None) == []
