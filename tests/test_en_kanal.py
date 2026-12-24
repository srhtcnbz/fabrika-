from fabrika import main as M, tts


def test_english_channel_config():
    chans = M.load_channels()
    en = next(c for c in chans if c["id"] == "promptlab_en")
    assert chans[0]["id"] == "demiryolu_tr"                       # ana kanal ilk sırada kalmalı (performans verisi ona ait)
    assert en["language"] == "en" and en["platforms"]["youtube"]["account"] == "facts_yt" and en["auto_publish"] is True      # 19 Ara: Serhat otomatik yayını açtı
    assert M.belgesel_due(en, 0) and en["generate_hour"] > chans[0]["generate_hour"]


def test_tts_style_follows_language():
    tts.MOOD[0], tts.LANG[0] = "belgesel", "en"
    b = tts._body("gemini-3.1-flash-tts-preview", "Hello", "Charon")
    assert "American English" in b["contents"][0]["parts"][0]["text"] and "Türkçe" not in b["contents"][0]["parts"][0]["text"]
    tts.LANG[0] = "tr"
    assert "Türkçe" in tts._body("gemini-3.1-flash-tts-preview", "Merhaba", "Charon")["contents"][0]["parts"][0]["text"]
    tts.MOOD[0] = None


def test_cinema_heading_uppercase_follows_video_language():
    """Sinema bölüm başlığı videonun diliyle büyütülür: İngilizce videoda noktalı İ çıkmaz, Türkçede korunur.
    14 Ara: İngilizce kanalın başlıkları 'RİSES', 'ANTARCTİCA' diye çiziliyordu (Türkçe büyük harf kuralı sabitti)."""
    import json, pathlib, re, shutil, subprocess
    import pytest
    node = shutil.which("node")
    if not node:
        pytest.skip("node yok")
    eng = (pathlib.Path(__file__).resolve().parent.parent / "fabrika" / "engine.html").read_text(encoding="utf-8")
    up = re.search(r"^const UP = .*$", eng, re.M).group(0)
    start = eng.index("function cineTag(")
    body = eng[start:eng.index("\nfunction ", start + 1)]
    assert "toLocaleUpperCase('tr')" not in body
    js = ("let S = null; const drawn = []; const plain = s => String(s).replace(/\\*/g, ''); const eo = x => x, seg = () => 1, disp = () => '', BAR = 0, P = {white: '#fff'};"
          "const ctx = new Proxy({}, {get: (t, k) => k === 'fillText' ? (s => drawn.push(s)) : k === 'measureText' ? (() => ({width: 1})) : (k in t ? t[k] : () => {}), set: (t, k, v) => (t[k] = v, true)});"
          + up + "\n" + body +
          "\nconst out = {}; for (const [lang, text] of [['en', 'Antarctica rises'], ['tr', 'ışık izi'], [null, 'kesit']]) {"
          " S = lang ? {lang} : null; drawn.length = 0; cineTag([text], 1, 5); out[lang || 'yok'] = drawn[0]; } console.log(JSON.stringify(out));")
    got = json.loads(subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout)
    assert got == {"en": "ANTARCTICA RISES", "tr": "IŞIK İZİ", "yok": "KESİT"}
