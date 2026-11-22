"""Çalıştır: python -m unittest discover -s tests   (ağ yok, ek bağımlılık yok; pyyaml gerekir)"""
import datetime as dt, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)                                    # load_channels() göreli channels.yaml okur
os.environ.setdefault("GITHUB_REPOSITORY", "srhtcnbz/fabrika-")  # storage.py import'ta ister

from fabrika import main  # noqa: E402

TR = main.TR
CH = [{"id": "a", "generate_hour": 13, "videos_per_day": 1}, {"id": "b", "generate_hour": 15, "videos_per_day": 2}]


def at(hour):
    return dt.datetime(2026, 11, 22, hour, 0, tzinfo=TR)


def item(ch, day="2026-11-22"):
    return {"channel": ch, "day": day, "status": "pending"}


class Pre(unittest.TestCase):
    def run_pre(self, hour, q, meta, env=None):
        with mock.patch.object(main, "load_channels", return_value=CH), \
                mock.patch.object(main.storage, "load_queue", return_value=q), \
                mock.patch.object(main.storage, "load_meta", return_value=meta), \
                mock.patch.object(main.dt, "datetime", wraps=dt.datetime) as d, \
                mock.patch.dict(os.environ, env or {}, clear=False):
            d.now.return_value = at(hour)
            return main.preflight()

    def test_before_hour(self):
        self.assertFalse(self.run_pre(12, [], {}))

    def test_due_by_hour(self):
        self.assertTrue(self.run_pre(13, [], {}))

    def test_quota_filled(self):
        self.assertFalse(self.run_pre(16, [item("a"), item("b"), item("b")], {}))
        self.assertTrue(self.run_pre(16, [item("a"), item("b")], {}))      # b'nin kotası eksik

    def test_old_day_not_counted(self):
        self.assertTrue(self.run_pre(13, [item("a", "2026-11-21")], {}))

    def test_force_adds_extra_on_first_channel_and_is_not_popped(self):
        q = [item("a"), item("b"), item("b")]
        meta = {"force_generate": True}
        self.assertTrue(self.run_pre(9, q, meta))                         # saat gelmedi, /uret ile yine de
        self.assertTrue(meta["force_generate"])                           # preflight silmez
        self.assertFalse(self.run_pre(9, q, {}))

    def test_github_output(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out")
            self.run_pre(13, [], {}, {"GITHUB_OUTPUT": out})
            self.run_pre(12, [], {}, {"GITHUB_OUTPUT": out})
            self.assertEqual(open(out).read().split(), ["generate=true", "generate=false"])


class Imports(unittest.TestCase):
    def test_main_import_is_light(self):
        code = (f"import sys; sys.path.insert(0, {str(ROOT)!r})\n"
                "import fabrika.main\n"
                "bad = ['fabrika.video','fabrika.render_scenes','fabrika.tts','fabrika.ideas','fabrika.analytics','playwright',"
                "'faster_whisper','edge_tts','imageio_ffmpeg','numpy','anthropic']\n"
                "print(','.join(m for m in bad if m in sys.modules))")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": str(ROOT)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "")


class Fps(unittest.TestCase):
    def test_resolve(self):
        from fabrika.fps import resolve_fps
        self.assertEqual(resolve_fps({}), 30)
        self.assertEqual(resolve_fps({"fps": 24}), 24)
        self.assertEqual(resolve_fps({"fps": "x"}), 30)
        self.assertEqual(resolve_fps({"fps": 0}), 30)


if __name__ == "__main__":
    unittest.main()
