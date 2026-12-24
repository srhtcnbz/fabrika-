"""25 Ara: yarışta kaybeden güçlü açılışlar kanal başına havuzda birikir."""
from fabrika import ideas


def test_havuz_guncelle():
    ad = [dict(soru="Akdeniz bir gün kuruyabilir mi?", tutar=82), dict(soru="Dünya'nın Satürn gibi halkası olsaydı?", tutar="76"),
          dict(soru="Bütün arılar yok olsaydı?", tutar=45), dict(soru="kısa", tutar=99), dict(tutar="?")]
    h = ideas.havuz_guncelle(["Ya Sahra yemyeşil olsaydı?", "Şimşeğin içi kaç derece?"], ad, ["Akdeniz bir gün kuruyabilir mi?", "Şimşeğin içi kaç derece?"])
    assert h == ["Dünya'nın Satürn gibi halkası olsaydı?", "Ya Sahra yemyeşil olsaydı?"]
    assert ideas.havuz_guncelle(h, ad, []) [0] == "Akdeniz bir gün kuruyabilir mi?"
    assert len(ideas.havuz_guncelle([f"Soru numara {i} nedir acaba{i}?" for i in range(40)], [], [])) <= 15
    assert ideas.havuz_guncelle(None, None, None) == []


def test_istemde(monkeypatch):
    monkeypatch.setattr(ideas, "HAVUZ", [["Ya Sahra yemyeşil olsaydı?"]])
    assert "Ya Sahra yemyeşil" in ideas._yaris()
    monkeypatch.setattr(ideas, "HAVUZ", [[]])
    assert "HAVUZ (" not in ideas._yaris()


def test_tohumlar_gecerli():
    for t in ideas.HAVUZ_TOHUM.values():
        assert ideas.havuz_guncelle(t, [], []) == t


def test_uretimde_kaydedilir():
    import inspect
    from fabrika import main
    s = inspect.getsource(main.generate)
    assert s.index("ideas.HAVUZ[0] =") < s.index("ideas.make_idea(") < s.index('meta.setdefault("havuz"')
