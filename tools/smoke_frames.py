"""Duman testi: bir spec'in belirli anlarını PNG olarak çizer (Playwright). Tam render değil.
Kullanım: PYTHONPATH=. python tools/smoke_frames.py SPEC.json OUT_DIR T1,T2,... [--fetch] [--look classic]
--fetch: spec'teki fotoğraf aramalarını Wikimedia Commons'tan çeker (ağ yoksa fail-open, çizimle devam)."""
import json, sys
from pathlib import Path
from fabrika import photos, render_scenes as rs
from fabrika.look import resolve_look
from playwright.sync_api import sync_playwright


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    spec = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    out = Path(a[1]); out.mkdir(parents=True, exist_ok=True)
    times = [float(x) for x in a[2].split(",")]
    if "--fetch" in sys.argv:
        print("kaynaklar:", photos.resolve(spec, title=spec.get("title", ""), suggest="--suggest" in sys.argv))
    if "--look" in sys.argv:
        spec["look"] = sys.argv[sys.argv.index("--look") + 1]
    brand = rs.load_brand(spec.get("brand_id", "hat_atolyesi"))
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": rs._fonts(brand), "lang": spec.get("lang", "tr"),
            "look": resolve_look(spec, brand), "photos": rs._photos(spec), "mascot": True}
    print("fotoğraf haritası:", full["photos"])
    with sync_playwright() as p:
        b = rs._launch(p)
        pg = rs._open(b)
        pg.evaluate("spec => init(spec)", full)
        for t in times:
            pg.evaluate(f"draw({t})")
            pg.screenshot(path=str(out / f"t{t:05.1f}.png"))
            print("yazıldı:", out / f"t{t:05.1f}.png")
        b.close()


main()
