import datetime as dt
from fabrika import outliers as O


class Req:
    def __init__(self, r): self.r = r
    def execute(self): return self.r


class YT:
    def __init__(self, vids, chans): self.vids, self.chans, self.calls = vids, chans, []
    def search(self): return self
    def videos(self): return self
    def channels(self): return self
    def list(self, **k):
        self.calls.append(k)
        if "q" in k:
            return Req({"items": [{"id": {"videoId": v["id"]}} for v in self.vids]})
        if k.get("part", "").startswith("snippet"):
            return Req({"items": self.vids})
        return Req({"items": self.chans})


def _v(i, title, views, ch, sec=45, lang="tr", pub="2026-12-10T10:00:00Z"):
    return {"id": i, "snippet": {"title": title, "channelId": ch, "channelTitle": ch, "publishedAt": pub, "defaultAudioLanguage": lang},
            "statistics": {"viewCount": str(views), "likeCount": "10"}, "contentDetails": {"duration": f"PT{sec}S"}}


NOW = dt.datetime(2026, 12, 13, 10, tzinfo=dt.timezone.utc)


def test_scan_filters_and_scores():
    yt = YT([_v("a", "Ay neden uzaklaşıyor?", 900000, "kucuk"), _v("b", "Moon facts", 900000, "kucuk", lang="en"),
             _v("c", "Uzun belgesel", 900000, "kucuk", sec=600), _v("d", "Az izlenen", 1000, "kucuk"),
             _v("e", "Piramitler nasıl yapıldı", 2000000, "buyuk")],
            [{"id": "kucuk", "statistics": {"subscriberCount": "2000"}}, {"id": "buyuk", "statistics": {"subscriberCount": "4000000"}}])
    out = O.scan(yt, ["uzay bilgileri"], NOW)
    assert set(out) == {"a", "e"}
    assert out["a"]["mult"] == 450.0 and out["e"]["mult"] == 0.5
    assert O.top(out)[0]["title"].startswith("Ay")                   # küçük kanalın patlaması önce
    assert yt.calls[0]["regionCode"] == "TR" and yt.calls[0]["videoDuration"] == "short"


def test_rotation_merge_and_note():
    assert O.todays_queries(0) == O.NICHES[:3] and O.todays_queries(len(O.NICHES) - 1)[1] == O.NICHES[0]
    assert O.todays_queries(0, O.NICHES_GLOBAL) == O.NICHES_GLOBAL[:3]
    old = {"x": {"title": "eski", "views": 50000, "mult": 1, "vpd": 1, "subs": 1, "sec": 30, "published": "2026-10-01"}}
    new = {"y": {"title": "yeni", "views": 80000, "mult": 40.0, "vpd": 9000, "subs": 2000, "sec": 30, "published": "2026-12-10"}}
    m = O.merge(old, new, dt.date(2026, 12, 13))
    assert list(m) == ["y"]
    n = O.note({"outliers": {"videos": m, "insight": "Kalıp: sır + rekor"}})
    assert "yeni" in n and "40.0x" in n and "KOPYALAMA" in n and "sır + rekor" in n
    assert O.note({}) == ""


def test_run_once_per_day(monkeypatch):
    saved = {}
    meta = {"outliers": {"day": "2026-12-13", "videos": {}}}
    monkeypatch.setattr(O.storage, "load_meta", lambda: dict(meta, **saved))
    monkeypatch.setattr(O.storage, "save_meta", lambda m: saved.update(m))
    assert O.run(yt=object(), today=dt.date(2026, 12, 13)) == meta["outliers"]      # bugün taranmış: API'ye dokunmaz
    yt = YT([_v("a", "Ay neden uzaklaşıyor?", 900000, "k")], [{"id": "k", "statistics": {"subscriberCount": "2000"}}])
    msgs = []
    o = O.run(yt=yt, today=dt.date(2026, 12, 14), notify_fn=msgs.append, ask=lambda p: "kalıplar")
    assert o["day"] == "2026-12-14" and "a" in o["videos"] and saved["outliers"]["i"] == 3 and saved["outliers"]["g"] == 3
    assert msgs and "Rekor" in msgs[0]


def test_global_market_keeps_english_and_higher_bar():
    yt = YT([_v("a", "Why the Moon is drifting away", 900000, "k", lang="en"), _v("b", "Ay neden uzaklaşıyor", 900000, "k"),
             _v("c", "Small english hit", 100000, "k", lang="en")], [{"id": "k", "statistics": {"subscriberCount": "5000"}}])
    out = O.scan(yt, ["space facts"], NOW, market="GLOBAL")
    assert set(out) == {"a"} and out["a"]["market"] == "GLOBAL"
    assert "regionCode" not in yt.calls[0] and yt.calls[0]["relevanceLanguage"] == "en"
    n = O.note({"outliers": {"videos": out}})
    assert "DÜNYADA" in n and "🌍" in n and "TÜRKİYE" not in n


def test_note_for_english_channel_shows_only_global():
    vids = {"a": {"title": "What if the Sun vanished", "views": 900000, "mult": 500.0, "vpd": 9, "subs": 1800, "sec": 30, "published": "2026-12-10", "market": "GLOBAL"},
            "b": {"title": "Ay neden uzaklaşıyor", "views": 90000, "mult": 40.0, "vpd": 9, "subs": 2000, "sec": 30, "published": "2026-12-10", "market": "TR"}}
    n = O.note({"outliers": {"videos": vids, "insight": "Türkçe kalıplar"}}, "en")
    assert "What if the Sun" in n and "Ay neden" not in n and "Türkçe kalıplar" not in n and "İngilizce" in n
