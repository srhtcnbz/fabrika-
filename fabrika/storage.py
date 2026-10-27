"""GitHub Releases ile depolama (ek hesap/kart yok). Videolar 'videos' release'inde,
kuyruk durumu 'state' release'inde queue.json olarak tutulur. Actions içinde `gh` hazır gelir."""
import os, json, shutil, subprocess, tempfile

REPO = os.environ["GITHUB_REPOSITORY"]          # Actions otomatik tanımlar
VIDEOS, STATE = "videos", "state"


def _gh(*args, check=True):
    return subprocess.run(["gh", *args, "-R", REPO], check=check, capture_output=True, text=True)


def _ensure(tag):
    if _gh("release", "view", tag, check=False).returncode != 0:
        _gh("release", "create", tag, "--title", tag, "--notes", "Fabrika depolama (otomatik)")


def _asset(key):
    return key.replace("/", "__")


def load_queue():
    _ensure(STATE)
    d = tempfile.mkdtemp()
    r = _gh("release", "download", STATE, "-p", "queue.json", "-D", d, "--clobber", check=False)
    p = os.path.join(d, "queue.json")
    return json.load(open(p, encoding="utf-8")) if r.returncode == 0 and os.path.exists(p) else []


def save_queue(q):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "queue.json")
    json.dump(q, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _gh("release", "upload", STATE, p, "--clobber")


def put_file(path, key):
    _ensure(VIDEOS)
    d = tempfile.mkdtemp()
    p = os.path.join(d, _asset(key))
    shutil.copy(path, p)
    _gh("release", "upload", VIDEOS, p, "--clobber")


def get_file(key):
    d = tempfile.mkdtemp()
    _gh("release", "download", VIDEOS, "-p", _asset(key), "-D", d, "--clobber")
    return os.path.join(d, _asset(key))


def delete_file(key):
    _gh("release", "delete-asset", VIDEOS, _asset(key), "-y", check=False)


def load_meta():
    _ensure(STATE)
    d = tempfile.mkdtemp()
    r = _gh("release", "download", STATE, "-p", "meta.json", "-D", d, "--clobber", check=False)
    p = os.path.join(d, "meta.json")
    return json.load(open(p, encoding="utf-8")) if r.returncode == 0 and os.path.exists(p) else {}


def save_meta(meta):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "meta.json")
    json.dump(meta, open(p, "w", encoding="utf-8"), indent=1)
    _gh("release", "upload", STATE, p, "--clobber")
