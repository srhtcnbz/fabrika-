from fabrika import review_stall as rs


def test_stalled():
    assert not rs.stalled([5])
    assert rs.stalled([5, 5])
    assert rs.stalled([6, 5])
    assert not rs.stalled([5, 6])
    assert rs.stalled([5, 7, 7])
    assert not rs.stalled(None)
    assert not rs.stalled([None, 5])


def test_enabled():
    assert rs.enabled({}.get("x"))
    assert rs.enabled("")
    for v in ("0", "off", "eski"):
        assert not rs.enabled(v)
