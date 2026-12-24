"""25 Ara: soru olmayan başlık yerine açılış sorusu; İngilizce kanalda da en az 4 gerçek çekim."""
import json
from fabrika import ideas


def test_baslik():
    s = [{"say": "What if the sky turned black at noon?"}]
    assert ideas.soru_baslik("Is the sky blue? Take away the air", s) == s[0]["say"]
    assert ideas.soru_baslik("Ya Cebelitarık Boğazı Kapansaydı?", [{"say": "Akdeniz kurusa geriye ne kalır?"}]) == "Akdeniz kurusa geriye ne kalır?"
    assert ideas.soru_baslik("Başlık", [{"say": "Soru değil."}]) == "Başlık"
    assert ideas.soru_baslik("Başlık", [{"say": "a" * 80 + "?"}]) == "Başlık"


def test_ingilizce_az_cekim_geri_cevrilir(monkeypatch):
    monkeypatch.delenv("FABRIKA_MIN_STOCK", raising=False)
    monkeypatch.setattr(ideas, "CINEMA", [True])
    istem = []

    def ask(p, **k):
        istem.append(p)
        n = 1 if len(istem) == 1 else 5
        sc = [dict(type="hook", lines=["What if"], say="What if the sky turned black at noon?", dur=4, prompt="black sky above a sunny noon beach")]
        sc += [dict(type="illus", say=f"Line number {i} here.", dur=5, prompt="ocean waves close up at noon", caption=["Sea"]) for i in range(4)]
        sc += [dict(type="outro", text="Air", say="Air keeps noon blue.", dur=4, prompt="blue sky over a calm sea")]
        for s in sc[:n]:
            s["stock"] = "ocean waves"
        return json.dumps(dict(title="Take away the air", caption="c", hashtags=[], claims=[], scenes=sc))
    monkeypatch.setattr(ideas, "_ask", ask)
    idea = ideas._blueprint_idea(dict(id="x", language="en", tone="t", niche="n", brand="tema_belgesel", fact_check=False), [])
    assert len(istem) == 2 and "GERÇEK ÇEKİM AZ: 1" in istem[1] and "en az 4" in istem[0]
    assert idea["title"] == "What if the sky turned black at noon?"
