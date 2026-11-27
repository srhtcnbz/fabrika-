"""engine3d.js çökme regresyonu: objesiz 'hook' sahnesi 3B'ye döner (defaultHook3d) ama setup() çağrılmıyordu ->
render() 'Cannot set properties of undefined (setting scene)' ile çöküyordu. Hazır-olma garantisi testi."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "fabrika" / "engine3d.js").read_text(encoding="utf-8")
HTML = (ROOT / "fabrika" / "engine.html").read_text(encoding="utf-8")


def test_render_guarded_by_ready_flag():
    body = JS.split("export function render(", 1)[1][:300]
    assert "readyFlag" in body and "throw" in body
    assert "export function isReady" in JS and "setupPromise" in JS


def test_init_computes_3d_need_after_default_hook():
    init = HTML.split("async function init(", 1)[1].split("draw(0); return TOTAL", 1)[0]
    assert init.index("defaultHook3d(sc)") < init.index("S.scenes.some(needs3d)") < init.index("E3.setup")


def _browser_spec(scenes):
    from fabrika import render_scenes as r
    brand = r.load_brand("hat_atolyesi")
    return {"scenes": scenes, "brand": brand, "fonts": r._fonts(brand), "lang": "tr", "mouth": None, "mascot": True,
            "look": "realistic", "photos": {}, "fps": 30}


@pytest.fixture(scope="module")
def page():
    pw = pytest.importorskip("playwright.sync_api")
    from fabrika import render_scenes as r
    with pw.sync_playwright() as p:
        try:
            b = r._launch(p)
        except Exception as e:  # Chromium yok -> tarayıcı testleri atlanır
            pytest.skip(f"chromium yok: {type(e).__name__}")
        yield r._open(b)
        b.close()


def test_hook_without_objects_renders_after_init(page):
    spec = json.loads((ROOT / "fabrika" / "example_spec.json").read_text(encoding="utf-8"))
    total = page.evaluate("spec => init(spec)", _browser_spec(spec["scenes"]))
    assert total > 0
    assert page.evaluate("window.E3.isReady()") is True
    page.evaluate("draw(0.1)")   # eskiden TypeError


def test_render_before_setup_fails_clearly(page):
    msg = page.evaluate("""async () => { const E = await import('./engine3d.js'); 
        const fresh = await import('./engine3d.js?x=' + Math.random());
        try { fresh.render({dur: 1}, 0, 0); return 'no-error' } catch (e) { return String(e.message) } }""")
    assert "hazır değil" in msg
