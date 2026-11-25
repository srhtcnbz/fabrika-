from pathlib import Path
"""PromptLab tarzı: 40 sn tavan ve kanca varsayılan görseli."""
from fabrika import spec as specmod
from fabrika.spec import SHORTS_MAX_SEC


def _base_scenes(hook_extra=None, hook_dur=3, mid_dur=5, n_mid=3):
    hook = {"type": "hook", "dur": hook_dur, "lines": ["Ya Ay", "yok olsaydı?"]}
    if hook_extra:
        hook.update(hook_extra)
    mid = {"type": "fact", "dur": mid_dur, "big": ["Sonuç"], "text": "gelgitler zayıflar"}
    outro = {"type": "outro", "dur": 3, "text": "kapanış"}
    return [hook] + [dict(mid) for _ in range(n_mid)] + [outro]


def test_shorts_cap_constant():
    assert SHORTS_MAX_SEC == 40


def test_overlong_spec_scaled_to_40():
    # 3+7.5*6+3 would be clipped per-scene; use many mid scenes at 7.5
    hook = {"type": "hook", "dur": 7.5, "lines": ["Kanca"]}
    fact = {"type": "fact", "dur": 7.5, "big": ["x"], "text": "y"}
    outro = {"type": "outro", "dur": 7.5, "text": "z"}
    scenes = [hook, fact, fact, fact, fact, fact, outro]  # 7*7.5 = 52.5
    v = specmod.validate({"scenes": scenes}, require_diagram=False)
    total = sum(s["dur"] for s in v["scenes"])
    assert total <= SHORTS_MAX_SEC + 1e-6
    assert all(s["dur"] >= 2.0 for s in v["scenes"])
    assert any("40" in w for w in v["warnings"])


def test_short_spec_unchanged():
    scenes = _base_scenes(hook_dur=3, mid_dur=4, n_mid=3)  # 3+12+3=18
    v = specmod.validate({"scenes": scenes}, require_diagram=False)
    total = sum(s["dur"] for s in v["scenes"])
    assert 17 <= total <= 19
    assert not any("sığdırıldı" in w for w in v["warnings"])


def test_hook_without_objects_gets_default_visual():
    v = specmod.validate({"scenes": _base_scenes()}, require_diagram=False)
    hook = v["scenes"][0]
    assert hook["type"] == "hook"
    assert not hook.get("objects")          # validate fotoğraf eklemeye yer bırakır
    specmod.ensure_hook_visual(hook)
    assert hook.get("objects"), hook
    solid = [o for o in hook["objects"] if o["k"] not in ("particles", "arrow", "orbitline", "photo")]
    assert solid, hook["objects"]
    cam = hook.get("camera") or {}
    assert cam.get("to") and cam["to"].get("pos")
    assert cam.get("at", 0) == 0
    assert cam.get("dur", 0) <= 2 + 1e-6


def test_engine_has_default_hook_fallback():
    src = (Path(__file__).resolve().parent.parent / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert "function defaultHook3d" in src
    assert "defaultHook3d(sc)" in src


def test_hook_with_objects_preserved():
    extra = {
        "env": "ocean",
        "objects": [{"k": "planet", "preset": "earth", "r": 2.2, "spin": 10, "pos": [1, 0, 0]}],
        "camera": {"pos": [0, 1, 8], "look": [0, 0, 0], "to": {"pos": [0, 0.5, 5]}, "at": 0, "dur": 2},
    }
    v = specmod.validate({"scenes": _base_scenes(hook_extra=extra)}, require_diagram=False)
    hook = v["scenes"][0]
    assert hook["env"] == "ocean"
    assert hook["objects"][0]["preset"] == "earth"
    assert hook["objects"][0]["r"] == 2.2
    assert hook["camera"]["pos"] == [0, 1, 8]
