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


def _sp(*srcs):
    return {"scenes": [{"type": "illus", "src": s} for s in srcs] + [{"type": "hook"}]}


def test_pending_images():
    assert rs.pending_images(_sp("a", None, None)) == 2
    assert rs.pending_images(None) == 0


def test_skip_fix_only_when_slow_stalled_and_many_images():
    many = _sp(None, None, "x")
    assert rs.skip_fix([5, 5], many, True)
    assert not rs.skip_fix([5, 5], many, False)          # hızlı sağlayıcı: eski yol
    assert not rs.skip_fix([5, 6], many, True)           # puan yükseliyor
    assert not rs.skip_fix([5], many, True)              # tek puan
    assert not rs.skip_fix([5, 5], _sp(None, "x"), True) # tek görsel ucuz


def test_slow_enabled():
    assert rs.slow_enabled("") and not rs.slow_enabled("0")


def test_imggen_slow(monkeypatch):
    from fabrika import imggen
    monkeypatch.setattr(imggen, "POLL", True)
    monkeypatch.setattr(imggen, "CF_ACC", "a"); monkeypatch.setattr(imggen, "CF_TOK", "t")
    monkeypatch.setattr(imggen, "CF_DEAD", [False]); assert not imggen.slow()
    monkeypatch.setattr(imggen, "CF_DEAD", [True]); assert imggen.slow()
    monkeypatch.setattr(imggen, "POLL", False); assert not imggen.slow()


def test_needs_retry(monkeypatch):
    monkeypatch.delenv("FABRIKA_GATE_SLOW", raising=False)
    assert rs.needs_retry(4, 5, False)          # hızlı sağlayıcı: eski davranış
    assert not rs.needs_retry(4, 5, True)       # yavaş: 1 puanlık açık tolere
    assert rs.needs_retry(3, 5, True)           # 2 puan açık: yine yeni fikir
    assert rs.needs_retry(3, 4, True)           # taban altı
    assert not rs.needs_retry(5, 5, True)
    assert not rs.needs_retry(4, None, True)
    monkeypatch.setenv("FABRIKA_GATE_SLOW", "0")
    assert rs.needs_retry(4, 5, True)           # eski yol
