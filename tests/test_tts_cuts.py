from fabrika import tts


def test_proportional_cut_basic():
    assert tts.proportional_cut(10.0, 5.0, 30.0) == 10.0


def test_proportional_cut_min_gap():
    assert tts.proportional_cut(5.1, 5.0, 30.0) == 5.4


def test_proportional_cut_no_room():
    assert tts.proportional_cut(29.9, 29.0, 30.0) is None


def test_proportional_cut_env_off(monkeypatch):
    monkeypatch.setenv("FABRIKA_TTS_CUT_FALLBACK", "0")
    assert tts.proportional_cut(10.0, 5.0, 30.0) is None


def test_cuts_without_silence(monkeypatch):
    monkeypatch.setattr(tts, "_silences", lambda p: [])
    cuts = tts._cuts_from_silence(["aaaa", "bbbb", "cccc"], "x", 12.0)
    assert cuts == {0: 4.0, 1: 8.0}


def test_cuts_without_silence_old_behaviour(monkeypatch):
    import pytest
    monkeypatch.setenv("FABRIKA_TTS_CUT_FALLBACK", "0")
    monkeypatch.setattr(tts, "_silences", lambda p: [])
    with pytest.raises(RuntimeError):
        tts._cuts_from_silence(["aaaa", "bbbb"], "x", 12.0)
