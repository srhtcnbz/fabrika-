from fabrika import main as M, tts


def test_english_channel_config():
    chans = M.load_channels()
    en = next(c for c in chans if c["id"] == "promptlab_en")
    assert chans[0]["id"] == "demiryolu_tr"                       # ana kanal ilk sırada kalmalı (performans verisi ona ait)
    assert en["language"] == "en" and en["platforms"]["youtube"]["account"] == "facts_yt" and en["auto_publish"] is False
    assert M.belgesel_due(en, 0) and en["generate_hour"] > chans[0]["generate_hour"]


def test_tts_style_follows_language():
    tts.MOOD[0], tts.LANG[0] = "belgesel", "en"
    b = tts._body("gemini-3.1-flash-tts-preview", "Hello", "Charon")
    assert "American English" in b["contents"][0]["parts"][0]["text"] and "Türkçe" not in b["contents"][0]["parts"][0]["text"]
    tts.LANG[0] = "tr"
    assert "Türkçe" in tts._body("gemini-3.1-flash-tts-preview", "Merhaba", "Charon")["contents"][0]["parts"][0]["text"]
    tts.MOOD[0] = None
