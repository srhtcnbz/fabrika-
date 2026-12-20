"""Öteki kanalların ölçümü (20 Ara): ana kanal dışındaki kanal (PromptLab Facts) yalnız ölçülür, hatası ana raporu durdurmaz,
gizleme ve Türkçe seri taraması o kanalda çalışmaz."""
import sys
import types

from fabrika import analytics, storage
from fabrika.analytics import collect_others, other_channels, other_lines

CHANS = [{"id": "demiryolu_tr", "platforms": {"youtube": {"account": "demiryolu_yt"}}},
         {"id": "promptlab_en", "platforms": {"youtube": {"account": "facts_yt"}}},
         {"id": "yalniz_tiktok", "platforms": {"tiktok": {"account": "x"}}}]


def test_only_non_primary_youtube_channels():
    assert other_channels(CHANS) == [("promptlab_en", "facts_yt")]
    assert other_channels(CHANS[:1]) == []
    assert other_channels() == [("promptlab_en", "facts_yt")]          # gerçek channels.yaml: Türkçe kanal ilk sırada, ölçülen öteki kanal İngilizce


def test_collect_others_writes_per_channel_and_keeps_history():
    meta = {"perf": {"tr": {"views": 9}}, "perf_other": {"promptlab_en": {"subs_hist": {"2026-12-19": 0}}}}
    calls = []
    fetch = lambda acct, cid: calls.append((acct, cid)) or ({"v1": {"title": "What if", "views": 120, "age_h": 30}}, 2)
    assert collect_others(meta, "2026-12-20", CHANS, fetch) == ["promptlab_en"]
    assert calls == [("facts_yt", "promptlab_en")]
    o = meta["perf_other"]["promptlab_en"]
    assert o["subs"] == 2 and o["at"] == "2026-12-20" and o["perf"]["v1"]["views"] == 120
    assert o["subs_hist"] == {"2026-12-19": 0, "2026-12-20": 2}
    assert meta["perf"] == {"tr": {"views": 9}}                          # ana kanalın verisine dokunulmaz


def test_failure_or_empty_channel_keeps_old_data():
    old = {"perf": {"v0": {"views": 5}}, "subs": 1, "at": "2026-12-19"}
    meta = {"perf_other": {"promptlab_en": dict(old)}}

    def boom(acct, cid):
        raise RuntimeError("invalid_grant")
    assert collect_others(meta, "2026-12-20", CHANS, boom) == []
    assert collect_others(meta, "2026-12-20", CHANS, lambda a, c: None) == []
    assert meta["perf_other"]["promptlab_en"] == old


def test_report_lines():
    perf = {"a": {"title": "What if Earth suddenly stopped spinning?", "views": 310, "age_h": 60, "engaged_pct": 41.5},
            "b": {"title": "What if every city went dark tonight?", "views": 12, "age_h": 50},
            "c": {"title": "young", "views": 40, "age_h": 5}, "d": {"title": "least", "views": 1, "age_h": 5}}
    lines = other_lines({"perf_other": {"promptlab_en": {"perf": perf, "subs": 3}}})
    assert lines[0] == "🌍 promptlab_en: 3 abone, 4 video, toplam 363 izlenme"
    assert "48 saatini dolduran 2 videodan 1 tanesi hiç dağıtılmadı" in lines[1]
    assert lines[2].strip() == "• 310 izl. (60 sa), geçilmeyen %41.5 - What if Earth suddenly stopped spinning?"
    assert len(lines) == 5 and "least" not in "".join(lines)             # yalnız en çok izlenen 3 video
    assert other_lines({}) == [] and other_lines({"perf_other": {"promptlab_en": {"perf": {}}}}) == []


class _Call:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return self.data


class _YT:
    """Sahte YouTube istemcisi: hangi uçların çağrıldığını kaydeder."""
    def __init__(self, log):
        self.log = log

    def channels(self):
        return self

    def playlistItems(self):
        return self

    def videos(self):
        return self

    def playlists(self):
        self.log.append("playlists")
        return self

    def list(self, **kw):
        self.log.append(("list", kw.get("part"), kw.get("id")))
        if kw.get("part") == "contentDetails" and kw.get("mine"):
            return _Call({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]})
        if kw.get("playlistId"):
            return _Call({"items": [{"contentDetails": {"videoId": "en1"}}]})
        if kw.get("part") == "statistics":
            return _Call({"items": [{"statistics": {"subscriberCount": "4"}}]})
        return _Call({"items": [{"id": "en1", "statistics": {"viewCount": "77"}, "status": {"privacyStatus": "public"},
                                 "snippet": {"title": "Kleopatra piramit #Shorts", "publishedAt": "2026-12-01T15:00:00Z"}}]})

    def update(self, **kw):
        self.log.append("update")
        return _Call({})

    def insert(self, **kw):
        self.log.append("insert")
        return _Call({"id": "PL"})


def test_collect_for_other_channel_never_prunes_or_sweeps(monkeypatch):
    log = []
    mod = types.ModuleType("googleapiclient.discovery")

    def build(name, *a, **k):
        if name != "youtube":
            raise RuntimeError("analytics yok")
        return _YT(log)
    mod.build = build
    monkeypatch.setitem(sys.modules, "googleapiclient", types.ModuleType("googleapiclient"))
    monkeypatch.setitem(sys.modules, "googleapiclient.discovery", mod)
    monkeypatch.setattr(analytics, "_creds", lambda account: account)
    queue = [{"channel": "demiryolu_tr", "results": {"youtube": "tr1"}, "format": "belgesel"},
             {"channel": "promptlab_en", "results": {"youtube": "en1"}, "format": "SIRALAMA", "belgesel": True}]
    monkeypatch.setattr(storage, "load_queue", lambda: queue)
    monkeypatch.setattr(storage, "load_meta", lambda: {})
    monkeypatch.setattr(storage, "save_meta", lambda m: None)
    monkeypatch.setattr(analytics.notify, "info", lambda *a, **k: True)
    analytics.collect("demiryolu_yt")                                    # ana kanal yolu: aynı sahte veride Türkçe seri listesi açar
    assert "insert" in log
    log.clear()
    perf, subs = analytics.collect("facts_yt", "promptlab_en")
    assert subs == 4 and perf["en1"]["views"] == 77 and perf["en1"]["format"] == "SIRALAMA" and perf["en1"]["source"] == "fabrika"
    # başlık Türkçe seri anahtarına uysa da öteki kanalda oynatma listesi açılmaz, video gizlenmez
    assert "update" not in log and "insert" not in log and "playlists" not in log
