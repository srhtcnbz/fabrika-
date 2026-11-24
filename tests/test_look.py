import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrika.look import resolve_look  # noqa: E402
from fabrika import spec as specmod  # noqa: E402


def test_default_is_realistic():
    assert resolve_look({}, {"theme": {}}, env={}) == "realistic"
    assert resolve_look(None, None, env={}) == "realistic"


def test_theme_look_used_when_spec_silent():
    assert resolve_look({}, {"theme": {"look": "classic"}}, env={}) == "classic"


def test_spec_overrides_theme():
    assert resolve_look({"look": "realistic"}, {"theme": {"look": "classic"}}, env={}) == "realistic"
    assert resolve_look({"look": "classic"}, {"theme": {"look": "realistic"}}, env={}) == "classic"


def test_env_override_wins_and_invalid_ignored():
    assert resolve_look({"look": "realistic"}, {}, env={"FABRIKA_LOOK": "Classic"}) == "classic"
    assert resolve_look({"look": "classic"}, {}, env={"FABRIKA_LOOK": "bogus"}) == "classic"
    assert resolve_look({"look": "nonsense"}, {}, env={}) == "realistic"


def test_validate_keeps_look():
    base = {"brand_id": "hat_atolyesi", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["a"]}, {"type": "fact", "dur": 3, "big": ["x"], "text": "t"},
        {"type": "fact", "dur": 3, "big": ["y"], "text": "t"}, {"type": "outro", "dur": 3}]}
    assert specmod.validate({**base, "look": "classic"}, require_diagram=False).get("look") == "classic"
    assert "look" not in specmod.validate({**base, "look": "x"}, require_diagram=False)


def test_render_scenes_passes_look():
    src = (Path(__file__).resolve().parent.parent / "fabrika" / "render_scenes.py").read_text(encoding="utf-8")
    assert src.count('"look": resolve_look(spec, brand)') == 2    # render_spec + contact_sheet
