"""Sahne spec'ini (JSON) engine.html ile kare kare çizip ffmpeg ile mp4'e çevirir."""
import base64, json, os, subprocess, tempfile
from pathlib import Path
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from .fps import resolve_fps

ROOT = Path(__file__).resolve().parent.parent
FPS = 30                  # varsayılan; spec["fps"] ile geçersiz kılınır (fabrika/fps.py)


def load_brand(brand_id):
    return json.loads((ROOT / "brands" / f"{brand_id}.json").read_text(encoding="utf-8"))


def _fonts(brand):
    out = []
    for fam, key in (("HADisplay", "display"), ("HAMono", "mono")):
        p = ROOT / brand["fonts"][key]
        out.append([fam, base64.b64encode(p.read_bytes()).decode(), "otf" if p.suffix == ".otf" else "ttf"])
    return out


GL_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]   # GPU'suz sunucuda yazılımsal WebGL
TYPES = {".html": "text/html", ".js": "text/javascript", ".json": "application/json"}


def _launch(p):
    try:
        return p.chromium.launch(args=GL_ARGS)
    except Exception:                      # indirilmiş chromium yoksa runner'daki Chrome'u dene
        return p.chromium.launch(channel="chrome", args=GL_ARGS)


def _open(b):
    """engine.html'i sahte bir http kökünden aç: ES modülleri (three.js) file:// üzerinden yüklenmez."""
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    base = Path(__file__).parent

    def serve(route):
        rel = route.request.url.split("fabrika.local/", 1)[1].split("?")[0]
        f = (base / rel).resolve()
        if base not in f.parents or not f.is_file():
            return route.fulfill(status=404, body="")
        route.fulfill(status=200, body=f.read_bytes(), headers={"content-type": TYPES.get(f.suffix, "application/octet-stream")})
    pg.route("http://fabrika.local/**", serve)
    pg.on("console", lambda m: m.type == "error" and print("motor:", m.text[:200]))
    pg.goto("http://fabrika.local/engine.html")
    return pg


def render_spec(spec, out_path, audio_path=None):
    """spec: {"scenes":[{type,dur,...}], "brand_id": "..."} -> out_path (mp4, 1080x1920, varsayılan 30 fps; spec["fps"] ile değişir)."""
    brand = load_brand(spec.get("brand_id", "hat_atolyesi"))
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": _fonts(brand), "lang": spec.get("lang", "tr"),
            "mouth": spec.get("mouth"), "mascot": spec.get("mascot", True)}
    fps = resolve_fps(spec)
    full["fps"] = fps                                    # engine.html ağız zarfını bu hızla okuyabilsin
    frames = tempfile.mkdtemp()
    with sync_playwright() as p:
        b = _launch(p)
        pg = _open(b)
        total = pg.evaluate("spec => init(spec)", full)
        n = int(total * fps)
        print(f"kareler: {n} @ {fps} fps", flush=True)
        for i in range(n):
            pg.evaluate(f"draw({i / fps})")
            pg.screenshot(path=f"{frames}/f_{i:05d}.jpg", type="jpeg", quality=97)
        b.close()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-v", "error", "-framerate", str(fps), "-i", f"{frames}/f_%05d.jpg"]
    if audio_path:
        cmd += ["-i", audio_path, "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest"]
    # keskinlik: düşük crf + animasyon ayarı; üst sınır 7 Mbit/sn (40 sn ≈ 35 MB, Telegram 50 MB sınırının altında)
    cmd += ["-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-crf", "17", "-maxrate", "7M", "-bufsize", "14M",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path


def mouth_envelope(voice_path, fps=None):
    """Seslendirmenin kare başına ses düzeyi (0-1): maskotun ağzı konuşmayla senkron açılıp kapansın."""
    fps = fps or FPS
    import numpy as np
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", voice_path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    a = np.abs(np.frombuffer(raw, np.float32))
    hop = 16000 // fps
    n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    ref = np.percentile(rms[rms > 1e-4], 90) if (rms > 1e-4).any() else 1.0
    env = np.clip(rms / max(ref, 1e-4), 0, 1)
    sm = np.convolve(env, [0.25, 0.5, 0.25], mode="same")   # titremesin
    return [round(float(x), 2) for x in sm]


def contact_sheet(spec, out_path):
    """Her sahnenin oturmuş anından bir kare (sahne sonuna yakın) -> numaralı tek görsel (öz denetim için)."""
    brand = load_brand(spec.get("brand_id", "hat_atolyesi"))
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": _fonts(brand), "lang": spec.get("lang", "tr")}
    d = tempfile.mkdtemp()
    t0, times = 0.0, []
    for sc in spec["scenes"]:
        times.append(t0 + sc["dur"] * 0.85)
        t0 += sc["dur"]
    with sync_playwright() as p:
        b = _launch(p)
        pg = _open(b)
        pg.evaluate("spec => init(spec)", full)
        for i, t in enumerate(times):
            pg.evaluate(f"draw({t})")
            pg.screenshot(path=f"{d}/s_{i:02d}.jpg", type="jpeg", quality=85)
        b.close()
    n = len(times)
    cols = 3 if n > 4 else n
    rows = (n + cols - 1) // cols
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-v", "error", "-framerate", "1", "-i", f"{d}/s_%02d.jpg",
                    "-vf", f"scale=432:-1,drawtext=text='%{{eif\\:n+1\\:d}}':x=16:y=16:fontsize=44:fontcolor=yellow:box=1:boxcolor=black@0.6,tile={cols}x{rows}:padding=8",
                    "-frames:v", "1", out_path], check=True)
    return out_path


