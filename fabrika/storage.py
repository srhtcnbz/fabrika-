"""GitHub Releases ile depolama (ek hesap/kart yok). Videolar 'videos' release'inde,
kuyruk durumu 'state' release'inde queue.json olarak tutulur. Actions içinde `gh` hazır gelir."""
import os, json, shutil, subprocess, tempfile

# Şifreleme: repo public olunca release dosyaları herkese açık. Kuyruk, meta (notlar, istatistik, sohbet kimliği) ve videolar
# AES-256 (openssl, pbkdf2) ile şifreli yüklenir. Anahtar: STATE_KEY env (iş akışı: secrets.STATE_KEY || secrets.YT_CLIENT_SECRET).
# Şifresiz eski dosyalar okunabilir (geçiş); şifreli dosya anahtarsız okunmaz -> HATA (boş durumla üzerine yazmamak için).
MAGIC = b"Salted__"


class NoKey(RuntimeError):
    pass


def _key():
    return os.environ.get("STATE_KEY", "")


def _openssl(args, src, dst):
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-md", "sha256", *args,
                    "-in", src, "-out", dst, "-pass", "env:STATE_KEY"], check=True, capture_output=True)


def _seal(path):
    """Dosyayı yerinde şifreler (anahtar yoksa dokunmaz)."""
    if not _key():
        return path
    _openssl(["-salt"], path, path + ".enc")
    os.replace(path + ".enc", path)
    return path


def _open_file(path):
    """Şifreliyse yerinde çözer; şifresizse olduğu gibi bırakır."""
    with open(path, "rb") as f:
        head = f.read(8)
    if head != MAGIC:
        return path
    if not _key():
        raise NoKey("şifreli depolama dosyası var ama STATE_KEY yok")
    _openssl(["-d"], path, path + ".dec")
    os.replace(path + ".dec", path)
    return path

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
    return json.load(open(_open_file(p), encoding="utf-8")) if r.returncode == 0 and os.path.exists(p) else []


def save_queue(q):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "queue.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False, indent=1)
    _gh("release", "upload", STATE, _seal(p), "--clobber")


def put_file(path, key):
    _ensure(VIDEOS)
    d = tempfile.mkdtemp()
    p = os.path.join(d, _asset(key))
    shutil.copy(path, p)
    _gh("release", "upload", VIDEOS, _seal(p), "--clobber")


def get_file(key):
    d = tempfile.mkdtemp()
    _gh("release", "download", VIDEOS, "-p", _asset(key), "-D", d, "--clobber")
    return _open_file(os.path.join(d, _asset(key)))


def delete_file(key):
    _gh("release", "delete-asset", VIDEOS, _asset(key), "-y", check=False)


def load_meta():
    _ensure(STATE)
    d = tempfile.mkdtemp()
    r = _gh("release", "download", STATE, "-p", "meta.json", "-D", d, "--clobber", check=False)
    p = os.path.join(d, "meta.json")
    return json.load(open(_open_file(p), encoding="utf-8")) if r.returncode == 0 and os.path.exists(p) else {}


def save_meta(meta):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "meta.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    _gh("release", "upload", STATE, _seal(p), "--clobber")
