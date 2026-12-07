from fabrika import music


def test_fix_gain_none_when_close():
    assert music.fix_gain_db(-12.5, -12.0) is None
    assert music.fix_gain_db(None, -12.0) is None


def test_fix_gain_targets_one_db_below_and_caps():
    assert abs(music.fix_gain_db(-16.38, -12.0) - 3.38) < 1e-9
    assert music.fix_gain_db(-40.0, -12.0) == 8.0


def test_fix_limit_default_env_and_clamp(monkeypatch):
    monkeypatch.delenv("FABRIKA_SES_FIX_LIMIT", raising=False)
    assert music.fix_limit() == 0.7
    monkeypatch.setenv("FABRIKA_SES_FIX_LIMIT", "0.6")
    assert music.fix_limit() == 0.6
    monkeypatch.setenv("FABRIKA_SES_FIX_LIMIT", "5")
    assert music.fix_limit() == 0.8
    monkeypatch.setenv("FABRIKA_SES_FIX_LIMIT", "abc")
    assert music.fix_limit() == 0.7
