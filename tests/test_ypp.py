"""YPP'ye uzaklık (25 Ara): son 90 günün izlenmesi Analytics API'den alınır, eşiklerle karşılaştırılır; hata raporu durdurmaz."""
import datetime as dt

from fabrika import analytics
from fabrika.analytics import collect_others, other_lines, views90, ypp_line

CHANS = [{"id": "demiryolu_tr", "platforms": {"youtube": {"account": "demiryolu_yt"}}},
         {"id": "promptlab_en", "platforms": {"youtube": {"account": "facts_yt"}}}]


class _Svc:
    """youtubeAnalytics taklidi: `fail` içindeki ölçüleri isteyen sorgu hata verir."""
    def __init__(self, rows, fail=()):
        self.rows, self.fail, self.calls = rows, fail, []

    def reports(self):
        return self

    def query(self, **kw):
        self.calls.append(kw)
        return self

    def execute(self):
        kw = self.calls[-1]
        if any(f in kw["metrics"] for f in self.fail):
            raise RuntimeError("Unknown identifier (engagedViews)")
        names = kw["metrics"].split(",")
        return {"columnHeaders": [{"name": n} for n in names], "rows": [r[:len(names)] for r in self.rows]}


def test_views90_window_and_engaged():
    svc = _Svc([[41200, 12900]])
    assert views90(today=dt.date(2026, 12, 25), service=svc) == {"views": 41200, "engaged": 12900}
    kw = svc.calls[0]
    assert kw["startDate"] == "2026-09-26" and kw["endDate"] == "2026-12-25" and kw["ids"] == "channel==MINE"
    assert "dimensions" not in kw                                        # kanal toplamı: video başına değil


def test_views90_falls_back_to_raw_views_and_survives_errors():
    svc = _Svc([[41200, 12900]], fail=("engagedViews",))
    assert views90(today=dt.date(2026, 12, 25), service=svc) == {"views": 41200, "engaged": None}
    assert [c["metrics"] for c in svc.calls] == ["views,engagedViews", "views"]
    assert views90(service=_Svc([[1, 1]], fail=("views",))) is None       # iki sorgu da olmadı
    assert views90(service=_Svc([])) is None                              # veri yok


def test_ypp_line_uses_engaged_and_names_raw():
    line = ypp_line(60, {"views": 41200, "engaged": 12900})
    assert line.startswith("💰 YPP (reklam geliri): abone 60/1.000, son 90 günde 12.900 nitelikli izlenme / 10 milyon (%0.13;")
    assert "günde ~143, gereken ~111.000" in line and line.endswith("reklam yok): %0.43")
    raw = ypp_line(7, {"views": 5000, "engaged": None})
    assert "5.000 ham izlenme" in raw and "(%0.05;" in raw
    assert ypp_line(60, None) == "" and ypp_line(None, {"views": 1, "engaged": 1}) == "" and ypp_line(60, {}) == ""
    assert "(%0;" in ypp_line(0, {"views": 0, "engaged": 0})


def test_other_channel_gets_ypp_and_failure_keeps_report():
    meta = {}
    fetch = lambda acct, cid: ({"v1": {"title": "What if", "views": 120, "age_h": 60}}, 7)
    seen = []
    assert collect_others(meta, "2026-12-25", CHANS, fetch, lambda acct: seen.append(acct) or {"views": 4000, "engaged": 1500}) == ["promptlab_en"]
    assert seen == ["facts_yt"]
    assert meta["perf_other"]["promptlab_en"]["ypp"] == {"views": 4000, "engaged": 1500, "at": "2026-12-25"}
    assert any("💰 YPP" in l and "abone 7/1.000" in l and "1.500 nitelikli" in l for l in other_lines(meta))

    def boom(acct):
        raise RuntimeError("quota")
    meta2 = {}
    assert collect_others(meta2, "2026-12-25", CHANS, fetch, boom) == ["promptlab_en"]     # 90 günlük sorgu düşse de kanal ölçülür
    assert "ypp" not in meta2["perf_other"]["promptlab_en"] and not any("YPP" in l for l in other_lines(meta2))
    meta3 = {}
    collect_others(meta3, "2026-12-25", CHANS, fetch)                    # sahte `fetch` varken gerçek API çağrılmaz
    assert "ypp" not in meta3["perf_other"]["promptlab_en"]


def test_perf_table_prints_ypp(monkeypatch, capsys):
    from fabrika import main, storage
    meta = {"perf": {}, "subs_hist": {"2026-12-25": 60}, "ypp": {"views": 41200, "engaged": 12900},
            "perf_other": {"promptlab_en": {"perf": {}, "subs": 7, "ypp": {"views": 4000, "engaged": 1500}}}}
    monkeypatch.setattr(storage, "load_meta", lambda: meta)
    monkeypatch.setattr(storage, "load_queue", lambda: [])
    main.perf_table()
    out = capsys.readouterr().out
    assert "PERF_YPP 💰 YPP (reklam geliri): abone 60/1.000, son 90 günde 12.900 nitelikli" in out
    assert "PERF_DIGER_YPP promptlab_en 💰 YPP (reklam geliri): abone 7/1.000" in out
    meta.pop("ypp")
    main.perf_table()
    assert "PERF_YPP veri yok" in capsys.readouterr().out
