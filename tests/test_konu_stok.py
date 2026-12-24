"""24 Ara: stokta bulunan konu kuralı iki kanalda da var; Telegram'a video yükleme ağ hatasında yeniden dener."""
import pytest, requests, yaml
from fabrika import ideas, notify


def test_konu_kurali_iki_kanalda(monkeypatch):
    monkeypatch.setattr(ideas, "CINEMA", [True])
    for ch in yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][:2]:
        p = ideas._blueprint_prompt(ch, [])
        assert p.count("KONU SEÇİMİ") == 1 and "Uzay yürüyüşü" in p


def test_video_yukleme_yeniden_dener(monkeypatch, tmp_path):
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    n = []

    class R:
        def raise_for_status(self): pass

    def post(url, **k):
        n.append(k["files"]["video"].read())
        if len(n) < 3:
            raise requests.ConnectionError("kesildi")
        return R()
    monkeypatch.setattr(notify.requests, "post", post)
    monkeypatch.setattr(notify, "chat", lambda: "1")
    monkeypatch.setattr("time.sleep", lambda s: None)
    it = dict(id="t", channel="c", title="t", caption="", hashtags=[])
    notify.send_for_review(it, str(v), auto=True, label="x")
    assert n == [b"x"] * 3
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError()))
    with pytest.raises(requests.ConnectionError):
        notify.send_for_review(it, str(v), auto=True, label="x")
