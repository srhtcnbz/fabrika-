"""kalite_kontrol.py: sentetik videolarla ölçüm doğrulaması (ffmpeg lavfi; ağ ve tarayıcı gerekmez)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrika import kalite_kontrol as K  # noqa: E402

FF = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(not (FF and shutil.which("ffprobe")), reason="ffmpeg/ffprobe yok")


def _mk(path, vf, af, dur=24, size="1080x1920"):
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", f"{vf}=s={size}:r=30:d={dur}" if "=" not in vf else vf,
                    "-f", "lavfi", "-i", af, "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    p = tmp_path_factory.mktemp("v") / "good.mp4"
    # hareketli gürültü + her ~3 sn'de renk değişimi (kesim) ; -12 LUFS civarı ses
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=24,hue=h=t*60:s=2",
                    "-f", "lavfi", "-i", "sine=f=220:d=24", "-af", "volume=0.5,loudnorm=I=-12:TP=-1.5:LRA=5",
                    "-t", "24", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p)], check=True)
    return p


@pytest.fixture(scope="module")
def bad(tmp_path_factory):
    p = tmp_path_factory.mktemp("v") / "bad.mp4"
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=640x360:r=24:d=8", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", "8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p)], check=True)
    return p


def test_probe(good):
    pr = K.probe(str(good))
    assert (pr["width"], pr["height"]) == (1080, 1920) and abs(pr["fps"] - 30) < 0.1 and pr["has_audio"]
    assert abs(pr["duration"] - 24) < 0.3


def test_static_silent_landscape_video_fails_hard(bad):
    r = K.olc(str(bad))
    by = {x["id"]: x for x in r["sonuclar"]}
    assert not r["gecti"]
    for k in ("format_9x16", "sure", "ilk_kare_hareket", "saniye_hareket", "sessizlik", "lufs", "ilk_ses"):
        assert by[k]["durum"] == "basarisiz", k
    assert K.main([str(bad)]) == 1


def test_good_video_measurements(good):
    r = K.olc(str(good))
    by = {x["id"]: x for x in r["sonuclar"]}
    assert by["format_9x16"]["durum"] == "gecti" and by["sure"]["durum"] == "gecti"
    assert by["sessizlik"]["durum"] == "gecti" and by["ilk_ses"]["durum"] == "gecti"
    assert by["lufs"]["durum"] == "gecti", by["lufs"]


def test_advisory_rules_only_warn(good):
    r = K.olc(str(good))
    for x in r["sonuclar"]:
        if x["seviye"] == "tavsiye":
            assert x["durum"] in ("gecti", "uyari")


def test_missing_file_returns_2(tmp_path):
    assert K.main([str(tmp_path / "yok.mp4")]) == 2
