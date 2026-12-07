import pytest
from fabrika import spec as specmod, illus, imggen


def _spec(extra):
    return specmod.validate({"scenes": [{"type": "hook", "dur": 3, "lines": ["Kitap"]}, extra, {"type": "outro", "dur": 3}]})


def test_illus_scene_validates_and_defaults_motion():
    sp = _spec({"type": "illus", "dur": 4, "prompt": "an old book on a wooden desk, candle light", "motion": "spin", "caption": ["Türlerin Kökeni"]})
    sc = sp["scenes"][1]
    assert sc["type"] == "illus" and sc["motion"] == "zoom_in" and sc["caption"] == ["Türlerin Kökeni"]


def test_illus_requires_prompt():
    with pytest.raises(specmod.SpecError):
        specmod._scene({"type": "illus", "dur": 4, "prompt": "kısa"}, 1)


def test_missing_counts_scenes_without_image(monkeypatch, tmp_path):
    monkeypatch.setattr(illus, "DIR", str(tmp_path))
    monkeypatch.setattr(imggen, "generate", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("kota")))
    sp = _spec({"type": "illus", "dur": 4, "prompt": "a lighthouse in a storm at night, waves"})
    assert illus.resolve(sp, "style", tries=1) == 0 and illus.missing(sp) == 1


def test_resolve_sets_src(monkeypatch, tmp_path):
    monkeypatch.setattr(illus, "DIR", str(tmp_path))
    monkeypatch.setattr(imggen, "generate", lambda prompt, path, style: open(path, "wb").write(b"x"))
    sp = _spec({"type": "illus", "dur": 4, "prompt": "a deep sea anglerfish glowing in the dark"})
    assert illus.resolve(sp, "style2") == 1 and sp["scenes"][1]["src"].startswith("./_photos/i_") and illus.missing(sp) == 0


def test_realistic_look_uses_photoreal_style():
    assert illus.style_for({"img_style": "flat vector"}, "realistic") == imggen.STYLE
    assert illus.style_for({"img_style": "flat vector"}, "classic") == "flat vector"


def test_quota_falls_back_to_photo(monkeypatch, tmp_path):
    monkeypatch.setattr(illus, "DIR", str(tmp_path))
    monkeypatch.setattr(illus, "QUOTA", [False])
    monkeypatch.setattr(imggen, "POLL", False)
    calls = []
    def boom(*a, **k):
        calls.append(1)
        raise RuntimeError("Cloudflare HTTP 429 you have used up your daily free allocation of 10,000 neurons")
    monkeypatch.setattr(imggen, "generate", boom)
    sp = _spec({"type": "illus", "dur": 4, "prompt": "Saturn's bright rings made of ice chunks, photorealistic", "caption": ["Buz halkalar"], "say": "Halkalar buz."})
    illus.resolve(sp, "s")
    assert illus.QUOTA[0] and len(calls) == 1
    assert illus.to_photo_fallback(sp) == 1
    sc = sp["scenes"][1]
    assert sc["type"] == "fact" and sc["bg_photo"].startswith("Saturn") and sc["say"] == "Halkalar buz." and illus.missing(sp) == 0


def test_pollinations_used_when_cloudflare_quota_out(monkeypatch, tmp_path):
    monkeypatch.setattr(imggen, "CF_DEAD", [False])
    monkeypatch.setattr(imggen, "available", lambda: True)
    monkeypatch.setattr(imggen, "POLL", True)
    def cf(*a): raise RuntimeError("Cloudflare HTTP 429 you have used up your daily free allocation")
    monkeypatch.setattr(imggen, "_cloudflare", cf)
    monkeypatch.setattr(imggen, "_pollinations", lambda p, path, st, size=None: open(path, "wb").write(b"x") and "pollinations/flux")
    out = tmp_path / "a.jpg"
    assert imggen.generate("a lighthouse", str(out)) == "pollinations/flux" and imggen.CF_DEAD[0]


def test_duplicate_topic_detection():
    from fabrika import ideas as I
    h = ["Okyanusun Sırları: Dünyanın En Büyük Şelalesi Denizde", "Uzayın Sırları: Satürn Suya Konsa Yüzerdi"]
    assert I._duplicate_of("Dünyanın en büyük şelalesi karada değil, suyun altında!", h)
    assert I._duplicate_of("Satürn suda yüzer mi?", h)
    assert not I._duplicate_of("Okyanus sırları: ahtapotun üç kalbi", h)
    assert not I._duplicate_of("Kara deliğe düşsen ne olur?", h)


def test_series_test_candidates_first():
    from fabrika import series as S
    sers = [{"name": "A", "keys": ["aaa"]}, {"name": "Spor", "keys": ["futbol"]}, {"name": "Tarih", "keys": ["antik"]}]
    name, why = S.pick(sers, {}, test=["Spor", "Tarih"], made={"Spor": 3})
    assert (name, why) == ("Tarih", "test")
    name, why = S.pick(sers, {}, test=["Spor"], made={"Spor": 3}, seed=1)
    assert why != "test"


def test_hook_outro_prompt_and_fill_ends():
    from fabrika import spec as S, illus
    sc = [{"type": "hook", "dur": 3, "lines": ["Ya top", "dönmeseydi?"], "prompt": "extreme close-up of a football in mid-air, motion blur",
           "env": "space", "objects": [{"k": "planet", "preset": "rock", "r": 1.5}]},
          {"type": "illus", "dur": 4, "prompt": "a football boot striking a ball, close-up"},
          {"type": "illus", "dur": 4, "prompt": "a ball curving around a wall, stadium"},
          {"type": "illus", "dur": 4, "prompt": "goalkeeper diving, ball in the top corner"},
          {"type": "outro", "dur": 3, "text": "Falso, topun havayla dansıdır."}]
    v = S.validate({"scenes": sc})
    h, o = v["scenes"][0], v["scenes"][-1]
    assert h.get("prompt") and not h.get("objects")          # görsel verilen kancada 3D kullanılmaz
    for i, x in enumerate(v["scenes"][1:4]):
        x["src"] = f"./_photos/i_{i}.jpg"
    illus.fill_ends(v)
    assert o["bg_src"] == "./_photos/i_2.jpg" and o["motion"] == "zoom_out"   # kapanış: son illüstrasyon
    assert h["bg_src"] == "./_photos/i_0.jpg"                  # kanca görseli üretilemediyse ilk illüstrasyon
    h["bg_src"] = "./_photos/x.jpg"; illus.fill_ends(v)
    assert h["bg_src"] == "./_photos/x.jpg"                    # var olanı ezmez
    assert S.validate(v)["scenes"][0].get("bg_src") == "./_photos/x.jpg"       # yeniden doğrulamada korunur


def test_fill_ends_keeps_3d():
    from fabrika import illus
    v = {"scenes": [{"type": "hook", "objects": [{"k": "planet"}]}, {"type": "illus", "src": "a.jpg"}, {"type": "outro", "objects": [{"k": "planet"}]}]}
    illus.fill_ends(v)
    assert "bg_src" not in v["scenes"][0] and "bg_src" not in v["scenes"][-1]


def test_brand_names_removed_from_prompts():
    from fabrika import imggen
    assert "geographic" not in imggen.clean("National Geographic wildlife photograph of a swimmer, BBC Earth style").lower()
    assert imggen.clean("a hummingbird hovering") == "a hummingbird hovering"


def test_photo_search_shortens_query(monkeypatch, tmp_path):
    from fabrika import photos
    asked = []

    def find(q):
        asked.append(q)
        return None
    monkeypatch.setattr(photos, "find", find)
    assert photos.fetch("giraffe standing alert African savanna") is None
    assert asked == ["giraffe standing alert African savanna", "giraffe standing alert", "giraffe standing"]


def test_photo_fallback_query_drops_adjectives():
    from fabrika import illus
    sp = {"scenes": [{"type": "illus", "prompt": "tall giraffe standing alert in African savanna", "caption": ["Zürafa"]}]}
    assert illus.to_photo_fallback(sp) == 1
    assert sp["scenes"][0]["bg_photo"].split()[0] == "giraffe"
