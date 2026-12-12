"""Sahne spec'ini (JSON) engine.html ile kare kare çizip ffmpeg ile mp4'e çevirir."""
import base64, json, os, subprocess, sys, tempfile
from pathlib import Path
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from .fps import resolve_fps
from .frame_split import resolve_workers, split_ranges
from .look import resolve_look
from .shot_mode import resolve_mode, cdp_params, use_canvas
from . import standartlar

ROOT = Path(__file__).resolve().parent.parent
FPS = 30                  # varsayılan; spec["fps"] ile geçersiz kılınır (fabrika/fps.py)


def load_brand(brand_id):
    return json.loads((ROOT / "brands" / f"{brand_id}.json").read_text(encoding="utf-8"))


def _photos(spec):
    """Önbellekteki Wikimedia fotoğrafları {arama: yol}; diskten okur, hata -> boş (fotoğrafsız çizim)."""
    try:
        from . import photos
        return photos.photo_map(spec)
    except Exception as e:
        print("fotoğraf haritası alınamadı:", type(e).__name__)
        return {}


def _fonts(brand):
    out = []
    for fam, key in (("HADisplay", "display"), ("HAMono", "mono")):
        p = ROOT / brand["fonts"][key]
        out.append([fam, base64.b64encode(p.read_bytes()).decode(), "otf" if p.suffix == ".otf" else "ttf"])
    return out


GL_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]   # GPU'suz sunucuda yazılımsal WebGL
TYPES = {".html": "text/html", ".js": "text/javascript", ".json": "application/json",
         ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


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


_CDP = {}   # sayfa -> CDP oturumu (None: kullanılamıyor, Playwright'a düş)


def _cdp(pg):
    if pg not in _CDP:
        try:
            _CDP[pg] = pg.context.new_cdp_session(pg) if resolve_mode() == "cdp" else None
        except Exception as e:
            print("CDP oturumu açılamadı, Playwright screenshot:", type(e).__name__, flush=True)
            _CDP[pg] = None
    return _CDP[pg]


def _shot(pg, frames, i, fps):
    t = i / fps
    path = f"{frames}/f_{i:05d}.jpg"
    if use_canvas():
        try:
            b64 = pg.evaluate(f"(async () => {{ if (window.prep) await window.prep({t}); draw({t}); return document.getElementById('c').toDataURL('image/jpeg', 0.95).split(',')[1]; }})()")
            if b64:
                Path(path).write_bytes(base64.b64decode(b64))
                return
        except Exception as e:
            print("canvas yakalama hatası, CDP'ye dönülüyor:", type(e).__name__, flush=True)
    pg.evaluate(f"(async () => {{ if (window.prep) await window.prep({t}); draw({t}); }})()")
    s = _cdp(pg)
    if s is not None:
        try:
            Path(path).write_bytes(base64.b64decode(s.send("Page.captureScreenshot", cdp_params(97))["data"]))
            return
        except Exception as e:
            print("CDP yakalama hatası, Playwright'a dönülüyor:", type(e).__name__, flush=True)
            _CDP[pg] = None
    pg.screenshot(path=path, type="jpeg", quality=97)


def _worker_main(job_path):
    """Ayrı süreçte kendi Chromium'unu açar, işte verilen [a, b) karelerini çizer."""
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    with sync_playwright() as p:
        br = _launch(p)
        try:
            pg = _open(br)
            pg.evaluate("spec => init(spec)", job["full"])
            for i in range(job["a"], job["b"]):
                _shot(pg, job["frames"], i, job["fps"])
        finally:
            br.close()


def _render_parallel(full, fps, n, frames, workers):
    """Kareleri alt süreçlere böler (multiprocessing yok: çağıran betiğin __main__'i yeniden yüklenmez).
    Hepsi başarılıysa True; hata olursa False (çağıran eksik kareleri tek işçiyle tamamlar)."""
    try:
        procs = []
        for k, (a, b_) in enumerate(split_ranges(n, workers)):
            jp = f"{frames}/job_{k}.json"
            Path(jp).write_text(json.dumps({"full": full, "fps": fps, "a": a, "b": b_, "frames": frames}), encoding="utf-8")
            procs.append(subprocess.Popen([sys.executable, "-m", "fabrika.render_scenes", "--worker", jp], cwd=str(ROOT)))
        ok = [pr.wait() == 0 for pr in procs]
        return all(ok) and all(os.path.exists(f"{frames}/f_{i:05d}.jpg") for i in range(n))
    except Exception as e:
        print("paralel render hatası:", repr(e)[:200], flush=True)
        return False


def render_spec(spec, out_path, audio_path=None):
    """spec: {"scenes":[{type,dur,...}], "brand_id": "..."} -> out_path (mp4, 1080x1920, varsayılan 30 fps; spec["fps"] ile değişir)."""
    brand = load_brand(spec.get("brand_id", "hat_atolyesi"))
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": _fonts(brand), "lang": spec.get("lang", "tr"),
            "mouth": spec.get("mouth"), "mascot": False if standartlar.sinema(spec) else spec.get("mascot", True), "look": resolve_look(spec, brand), "photos": _photos(spec),
            "kalite": standartlar.motor_ayarlari(spec), "loop": spec.get("loop")}
    fps = resolve_fps(spec)
    full["fps"] = fps                                    # engine.html ağız zarfını bu hızla okuyabilsin
    frames = tempfile.mkdtemp()
    total = sum(float(sc.get("dur", 0)) for sc in spec["scenes"])
    n = int(total * fps)
    workers = resolve_workers(n_frames=n)
    print(f"kareler: {n} @ {fps} fps, işçi: {workers}", flush=True)
    done = workers > 1 and _render_parallel(full, fps, n, frames, workers)
    if not done:
        if workers > 1:
            print("paralel render başarısız; eksik kareler tek işçiyle çiziliyor", flush=True)
        with sync_playwright() as p:
            b = _launch(p)
            try:
                pg = _open(b)
                pg.evaluate("spec => init(spec)", full)
                for i in range(n):
                    if not os.path.exists(f"{frames}/f_{i:05d}.jpg"):
                        _shot(pg, frames, i, fps)
            finally:
                b.close()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-v", "error", "-framerate", str(fps), "-i", f"{frames}/f_%05d.jpg"]
    if audio_path:
        cmd += ["-i", audio_path, "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest"]
    # keskinlik: düşük crf + animasyon ayarı; üst sınır 7 Mbit/sn (40 sn ≈ 35 MB, Telegram 50 MB sınırının altında)
    # hazır AAC (m4a, music.mix/normalize çıktısı) yeniden kodlanmaz: ikinci AAC turu true-peak'i ~1 dB şişirir
    acodec = ["copy"] if (audio_path and str(audio_path).endswith(".m4a")) else ["aac", "-b:a", "160k"]
    preset = os.environ.get("FABRIKA_X264_PRESET", "fast").strip() or "fast"
    cmd += ["-c:v", "libx264", "-preset", preset, "-tune", "animation", "-crf", "17", "-maxrate", "7M", "-bufsize", "14M",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", *acodec, "-movflags", "+faststart", out_path]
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
    full = {"scenes": spec["scenes"], "brand": brand, "fonts": _fonts(brand), "lang": spec.get("lang", "tr"), "mascot": not standartlar.sinema(spec), "look": resolve_look(spec, brand), "photos": _photos(spec),
            "kalite": standartlar.motor_ayarlari(spec), "loop": spec.get("loop")}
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
            pg.evaluate(f"(async () => {{ if (window.prep) await window.prep({t}); draw({t}); }})()")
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




if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    _worker_main(sys.argv[2])
