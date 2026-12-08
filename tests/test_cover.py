import os, subprocess, shutil, pytest
os.environ.setdefault("TG_TOKEN", "x"); os.environ.setdefault("TG_CHAT_ID", "1")

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")


def _clip(path, size):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=30:duration=3", "-pix_fmt", "yuv420p", path], check=True)


def test_cover_from_vertical_only(tmp_path):
    from fabrika import publish_yt
    v, h = str(tmp_path / "v.mp4"), str(tmp_path / "h.mp4")
    _clip(v, "540x960"); _clip(h, "960x540")
    out = publish_yt.cover_frame(v)
    assert out and os.path.getsize(out) < 2_000_000
    assert publish_yt.cover_frame(h) is None


def test_set_cover_failure_is_not_fatal(tmp_path):
    from fabrika import publish_yt
    v = str(tmp_path / "v.mp4"); _clip(v, "540x960")

    class YT:
        def thumbnails(self):
            raise RuntimeError("403 forbidden")
    publish_yt.COVER_ENABLED = True
    try:
        assert publish_yt.set_cover(YT(), "abc", v) is False
    finally:
        publish_yt.COVER_ENABLED = False


def test_cover_without_system_ffmpeg(tmp_path, monkeypatch):
    """Yayın işinde ffmpeg/ffprobe PATH'te yok; gömülü ikiliyle çalışmalı."""
    import shutil
    from fabrika import publish_yt
    pytest.importorskip("imageio_ffmpeg")
    v = str(tmp_path / "v.mp4"); _clip(v, "540x960")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    out = publish_yt.cover_frame(v)
    assert out and os.path.getsize(out) > 1000


def test_poll_requirements_have_ffmpeg():
    assert "imageio-ffmpeg" in open("requirements-poll.txt").read()


def test_cover_disabled_by_default(tmp_path):
    """8 Ara: kapak yükleme dağıtımı bozuyor şüphesiyle kapalı; açmak bilinçli bir karar olmalı."""
    from fabrika import publish_yt
    assert publish_yt.COVER_ENABLED is False

    class YT:
        def thumbnails(self):
            raise AssertionError("kapalıyken API çağrılmamalı")
    assert publish_yt.set_cover(YT(), "abc", str(tmp_path / "yok.mp4")) is False
