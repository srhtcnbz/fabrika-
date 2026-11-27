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
