import re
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


def test_sun_and_hook_typography():
    root = Path(__file__).resolve().parent.parent
    engine3d_path = root / "fabrika" / "engine3d.js"
    engine_html_path = root / "fabrika" / "engine.html"

    e3d_code = engine3d_path.read_text(encoding="utf-8")
    html_code = engine_html_path.read_text(encoding="utf-8")

    color_match = re.search(r"new\s+THREE\.Color\s*\(\s*([\d\.]+)\s*,\s*([\d\.]+)\s*,\s*([\d\.]+)\s*\)", e3d_code)
    assert color_match, "Could not find THREE.Color(...) in engine3d.js"
    r_val, g_val, b_val = map(float, color_match.groups())
    assert r_val <= 1.3 and g_val <= 1.3 and b_val <= 1.3, f"Sun color components too high: {r_val}, {g_val}, {b_val}"

    light_match = re.search(r"new\s+THREE\.PointLight\s*\([^,]+,\s*([^\)]+)\)", e3d_code)
    assert light_match, "Could not find THREE.PointLight in engine3d.js"
    light_expr = light_match.group(1)
    assert "400" not in light_expr, "PointLight intensity factor should be far below 400"

    assert "hasSun" in e3d_code, "engine3d.js missing hasSun check"
    assert "bloom.strength" in e3d_code, "engine3d.js missing bloom.strength assignment"

    for func_name in ["sHook", "hookText"]:
        func_start = html_code.find(f"function {func_name}")
        assert func_start != -1, f"Missing function {func_name} in engine.html"
        
        next_func = html_code.find("function ", func_start + 1)
        func_body = html_code[func_start:next_func if next_func != -1 else len(html_code)]
        
        sub_font_match = re.search(r"ctx\.font\s*=\s*mono\s*\(\s*(\d+)\s*\)", func_body)
        assert sub_font_match, f"{func_name} missing mono() font in subtitle"
        assert int(sub_font_match.group(1)) >= 50, f"{func_name} subtitle font size too small"

        assert "roundRect" in func_body, f"{func_name} missing roundRect backing fill"
        assert "rgba(6,14,26" in func_body, f"{func_name} missing correct backing fill color"

        shadow_blur_matches = re.findall(r"shadowBlur\s*=\s*(\d+)", func_body)
        assert "40" in shadow_blur_matches, f"{func_name} title shadowBlur = 40 missing"

