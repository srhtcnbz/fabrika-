from fabrika.shot_mode import resolve_mode, cdp_params


def test_varsayilan_cdp():
    assert resolve_mode("") == "cdp"
    assert resolve_mode(None) in ("cdp", "pw")


def test_eski_yol():
    for v in ("pw", "PW", "0", "off", " playwright "):
        assert resolve_mode(v) == "pw"


def test_bilinmeyen_cdp():
    assert resolve_mode("1") == "cdp"


def test_cdp_params():
    p = cdp_params(97)
    assert p["format"] == "jpeg" and p["quality"] == 97
