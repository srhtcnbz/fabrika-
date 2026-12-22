"""Gerçek çekim ölçümü (22 Ara): "sinematik belgesel (gerçek stok çekim)" diye üretilen videoların render edilen hâlinde kaç sahne
gerçekten hareketli çekim? 21 Ara'nın 5 Türkçe videosunda öz denetim bütün stok sahneleri silmişti. Yalnız ölçüm."""
from fabrika.analytics import breakdown_lines, footage, footage_groups
from fabrika.main import _fg


def _it(*scenes):
    return {"spec": {"scenes": list(scenes)}}


def test_counts_scenes_that_kept_their_frames():
    hook, still = {"type": "hook", "stock": "full moon", "frames": ["a.jpg", "b.jpg"]}, {"type": "illus", "prompt": "x", "src": "i.png"}
    dropped = {"type": "illus", "stock": "aurora", "prompt": "x"}                 # sorgu duruyor ama kare yok: çekim bulunamadı / silindi
    assert footage(_it(hook, still, dropped, {"type": "outro", "frames": ["c.jpg"]})) == (2, 4)
    assert footage(_it(still, still)) == (0, 2)
    assert footage(_it({"type": "s3d"}, {"type": "diagram"})) is None           # önceki tarz: ölçülecek sahne yok
    assert footage({}) is None and footage(None) is None and footage({"spec": None}) is None and footage({"spec": {"scenes": ["x"]}}) is None


def test_recorded_count_survives_spec_removal():
    """review() yayınlanan videonun spec'ini kuyruktan siler: sayı üretim anında kayda yazılır ve oradan okunur."""
    assert footage({"real": 0, "shots": 6}) == (0, 6) and footage({"real": 3, "shots": 5, "spec": None}) == (3, 5)
    assert footage({"real": 1, "shots": 6, "spec": {"scenes": [{"type": "hook", "frames": ["a"]}] * 2}}) == (1, 6)   # kayıt önce gelir
    import inspect
    from fabrika import main
    src = inspect.getsource(main.generate)
    assert 'item["real"], item["shots"] = fg' in src and src.index("analytics.footage(item)") < src.index("q.append(item)")


def _p(views, real, age=100, belgesel=True, source="fabrika", engaged=None):
    p = dict(title="t", views=views, age_h=age, belgesel=belgesel, source=source, pub_h=16)
    if real is not None:
        p["real"], p["shots"] = real, 6
    if engaged is not None:
        p["engaged_pct"] = engaged
    return p


def test_groups_mature_documentaries_by_real_footage():
    rows = [_p(10, 0), _p(100, 0, engaged=20), _p(300, 0, engaged=30), _p(900, 4), _p(1000, 5), _p(400, 3),
            _p(5000, 1), _p(6000, 2),                      # 2 video: grup olmaz
            _p(9999, 0, age=20), _p(8888, 0, belgesel=False), _p(7777, 0, source="diğer"), _p(6666, None)]
    g = footage_groups({i: p for i, p in enumerate(rows)})
    assert list(g) == ["hiç yok", "3+ sahne"]
    assert g["hiç yok"] == dict(n=3, median=100, dead=1, seed=0, engaged=25.0) and g["3+ sahne"]["median"] == 900 and g["3+ sahne"]["seed"] == 2
    assert footage_groups(None) == {} and footage_groups({"a": dict(views=5, age_h=90, belgesel=True)}) == {}


def test_line_is_written_even_for_a_single_group():
    lines = breakdown_lines({i: _p(v, 0) for i, v in enumerate((10, 100, 300))})
    assert lines == ["🎥 Gerçek çekim (48 saat+, belgesel): hiç yok: 3 video, medyan 100, 0 tanesi 900+, 1 ölü"]


def test_perf_table_cell():
    assert _fg({"real": 0, "shots": 6}) == "0/6" and _fg({"real": 5, "shots": 5}) == "5/5" and _fg({"views": 3}) == ""
