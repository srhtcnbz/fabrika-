"""22 Ara: Türkçe belgeselde en az 4 gerçek çekim planı (belgesel.min_stock, FABRIKA_MIN_STOCK=0 eski yol)."""
from fabrika import belgesel


def _scenes(stock_n, n=6):
    lines = ["Bir ağacın yaşını nasıl okursunuz?",
             "Kesilmiş gövdeye yakından bakınca iç içe halkalar görürsünüz.",
             "İlkbaharda büyüyen açık renkli dokuyu daha koyu bir şerit izler.",
             "Peki bu iki renk kaç yılı anlatır?",
             "Birlikte tek bir yılı gösterirler.",
             "İşte ağacın yaşını bu çiftleri sayarak tahmin edersiniz."][:n]
    sc = [dict(type="illus", say=x, dur=5, prompt="tree rings macro") for x in lines]
    sc[0].update(type="hook")
    sc[-1].update(type="outro", text="Bir yıl")
    for s in sc[:stock_n]:
        s["stock"] = "tree rings closeup"
    return sc


def test_default_and_off(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    assert belgesel.min_stock() == 4 and "en az 4" in belgesel.stock_rule()
    monkeypatch.setenv("FABRIKA_MIN_STOCK", "0")
    assert belgesel.min_stock() == 0 and "gerçekten uygun" in belgesel.stock_rule()
    assert "prompt ver" in belgesel.critic_stock_note()


def test_issue_strict_only(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    assert "Gerçek çekim az" in (belgesel.issue(_scenes(1)) or "")
    assert "Gerçek çekim az" not in (belgesel.issue(_scenes(1), strict=False) or "")
    assert "Gerçek çekim az" not in (belgesel.issue(_scenes(4)) or "")


def test_keep_stock(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    old = _scenes(5)
    old[1]["gecmis"] = True
    new = _scenes(0)
    assert belgesel.keep_stock(new, old) == 4 and belgesel.stock_count(new) == 4
    assert not new[1].get("stock")          # geçmiş canlandırmasına stok geri konmaz
    monkeypatch.setenv("FABRIKA_MIN_STOCK", "0")
    assert belgesel.keep_stock(_scenes(0), old) == 0
