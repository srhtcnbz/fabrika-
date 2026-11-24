import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrika.frame_split import resolve_workers, split_ranges  # noqa: E402


def test_split_covers_exactly():
    for n in (1, 2, 7, 100, 1253):
        for w in (1, 2, 3, 4, 8):
            r = split_ranges(n, w)
            assert r[0][0] == 0 and r[-1][1] == n
            assert all(a[1] == b[0] for a, b in zip(r, r[1:]))
            assert all(e > s for s, e in r)
            sizes = [e - s for s, e in r]
            assert max(sizes) - min(sizes) <= 1
            assert len(r) == min(w, n)


def test_split_empty_and_bad():
    assert split_ranges(0, 4) == []
    assert split_ranges(5, 0) == [(0, 5)]


def test_workers_env():
    assert resolve_workers({}, cpus=8) == 4
    assert resolve_workers({}, cpus=2) == 2
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "1"}, cpus=8) == 1
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "3"}, cpus=8) == 3
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "abc"}, cpus=4) == 4
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "0"}, cpus=4) == 1
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "-2"}, cpus=4) == 1
    assert resolve_workers({"FABRIKA_RENDER_WORKERS": "6"}, cpus=4, n_frames=2) == 2
