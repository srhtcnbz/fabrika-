"""Sahne spec'ini (JSON) engine.html ile kare kare çizip ffmpeg ile mp4'e çevirir."""
import base64, json, os, subprocess, tempfile
from pathlib import Path
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FPS = 30


def load_brand(brand_id):
    return json.loads((ROOT / "brands" / f"{brand_id}.json").read_text(encoding="utf-8"))


def _fonts(brand):
    out = []
    for fam, key in (("HADisplay", "display"), ("HAMono", "mono")):
        p = ROOT / brand["fonts"][key]
        out.append([fam, base64.b64encode(p.read_bytes()).decode(), "otf" if p.suffix == ".otf" else "ttf"])
    return out


def _launch(p):
    try:
        return p.chromium.launch()
    except Exception:                      # indirilmiş chromium yoksa runner'daki Chrome'u dene
        return p.chromium.launch(channel="chrome")


def render_spec(spec, out_path, audio_path=None):
    """spec: {"scenes":[{type,dur,...}], "brand_id": "..."} -> out_path (mp4, 1080x1920, 30 fps)."""
    brand = load_brand(spec.get("brand_id", "hat_atolyesi"))
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": _fonts(brand)}
    frames = tempfile.mkdtemp()
    with sync_playwright() as p:
        b = _launch(p)
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto("file://" + str(Path(__file__).with_name("engine.html")))
        total = pg.evaluate("spec => init(spec)", full)
        n = int(total * FPS)
        for i in range(n):
            pg.evaluate(f"draw({i / FPS})")
            pg.screenshot(path=f"{frames}/f_{i:05d}.jpg", type="jpeg", quality=97)
        b.close()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-v", "error", "-framerate", str(FPS), "-i", f"{frames}/f_%05d.jpg"]
    if audio_path:
        cmd += ["-i", audio_path, "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest"]
    # keskinlik: düşük crf + animasyon ayarı; üst sınır 7 Mbit/sn (40 sn ≈ 35 MB, Telegram 50 MB sınırının altında)
    cmd += ["-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-crf", "17", "-maxrate", "7M", "-bufsize", "14M",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path
