from fabrika import ideas


def test_title_kind():
    assert ideas.title_kind("Ya Güneş şu an sönseydi?") == "ya"
    assert ideas.title_kind("Devekuşu başını gerçekten kuma gömer mi?") == "efsane"
    assert ideas.title_kind("Bebeğini 3,5 yıl karnında taşıyan hayvan hangisi?") == "soru"
    assert ideas.title_kind("Dünyanın en uzun dağ zinciri karada değil!") == "gercek"


def test_ya_at_most_one_in_three():
    assert not ideas.title_ok("Ya hava incelseydi?", ["Yıldırım aslında tam tersi!", "Ya golf topuna Ay'da vursan?"])
    assert not ideas.title_ok("Ya hava incelseydi?", ["Ya karınca kadar güçlü olsaydın?", "Balina kaç fil eder?"])
    assert ideas.title_ok("Ya hava incelseydi?", ["Ya A olsaydı?", "Balina kaç fil eder?", "Deve gerçekten su taşır mı?"])
    assert ideas.title_ok("Balina kaç fil eder?", ["Ya A?", "Ya B?"])


def test_pattern_rotates_and_skips_ya():
    seen = set()
    for n in range(8):
        name, _ = ideas.title_pattern(["x"] * n, ["Ya A olsaydı?", "Ya B olsaydı?"])
        assert name != "ya"
        seen.add(name)
    assert len(seen) >= 2
    assert "ya" in {ideas.title_pattern(["x"] * n, ["Balina kaç fil eder?", "Deve gerçekten su taşır mı?", "Şelale karada değil!"])[0] for n in range(8)}


def test_prompt_carries_title_pattern():
    ideas.RECENT[0] = ["Ya A olsaydı?"]
    txt = ideas._variety(["a", "b", "c"])
    assert "BAŞLIK KALIBI" in txt and "Varsayım" not in txt
    ideas.RECENT[0] = None
