"""Claude aboneliği anahtarı, bilgisayarsız: GitHub Actions'ta `claude setup-token` çalışır.
Giriş bağlantısı Telegram'a gelir; telefonda açıp giriş yap, sayfadaki kodu bota mesaj olarak yaz.
Oluşan anahtar Telegram'a gönderilir -> GitHub secret CLAUDE_CODE_OAUTH_TOKEN olarak yapıştır, mesajı sil."""
import fcntl, os, pty, re, select, signal, struct, sys, termios, time, requests
from . import notify

ANSI = re.compile(rb"\x1b\[[0-9;?>]*[a-zA-Z]|\x1b\][^\x07]*\x07|\x1b[()][A-Z0-9]")


def _read(fd, secs, until=None):
    buf, t0 = b"", time.time()
    while time.time() - t0 < secs:
        r, _, _ = select.select([fd], [], [], 1)
        if r:
            try:
                buf += os.read(fd, 65536)
            except OSError:
                break
            if until and until(ANSI.sub(b"", buf).decode(errors="replace")):
                break
    return ANSI.sub(b"", buf).decode(errors="replace")


def _wait_code(timeout=600):
    """Sahip sohbetten gelen ilk komut olmayan metni bekler (diğer güncellemeleri tüketmez)."""
    api, owner, off, t0 = notify.API, notify.chat(), None, time.time()
    while time.time() - t0 < timeout:
        p = {"timeout": 20}
        if off:
            p["offset"] = off
        for u in requests.get(f"{api}/getUpdates", params=p, timeout=40).json().get("result", []):
            m = u.get("message") or {}
            txt = (m.get("text") or "").strip()
            if str(m.get("chat", {}).get("id")) == owner and txt and not txt.startswith("/"):
                requests.get(f"{api}/getUpdates", params={"offset": u["update_id"] + 1}, timeout=40)
                try:
                    requests.post(f"{api}/deleteMessage", json={"chat_id": owner, "message_id": m["message_id"]}, timeout=30)
                except Exception:
                    pass
                return txt
            off = u["update_id"]          # bu güncellemeyi onaylamadan bir sonrakine bak (komutlar kaybolmasın)
            off += 1
    return None


def main():
    env = dict(os.environ, BROWSER="true", TERM="xterm-256color")
    env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe("claude", ["claude", "setup-token"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 1000, 0, 0))
    out = _read(fd, 60, until=lambda s: "Paste code" in s)
    m = re.search(r"https://claude\.(?:com|ai)/\S*oauth/authorize\S+", out.replace("\r", ""))
    if not m:
        notify.info("❌ Claude giriş bağlantısı alınamadı, iş akışını yeniden çalıştır.")
        print(out[-1500:])
        sys.exit(1)
    url = m.group(0)
    notify.info("🔑 Claude aboneliği bağlantısı\n1) Bu bağlantıyı aç ve Claude hesabınla giriş yap:\n" + url +
                "\n\n2) Sayfada çıkan kodu kopyala ve buraya mesaj olarak gönder (10 dk içinde).")
    code = _wait_code()
    if not code:
        notify.info("⌛ Kod gelmedi, süre doldu. claude-auth iş akışını yeniden çalıştır.")
        os.kill(pid, signal.SIGTERM)
        sys.exit(1)
    code = re.sub(r"\s+", "", code)
    print(f"kod alındı: {len(code)} karakter, '#' içeriyor: {'#' in code}")
    os.write(fd, code.encode())
    _read(fd, 2)
    os.write(fd, b"\r")
    out2 = _read(fd, 150, until=lambda s: re.search(r"sk-ant-oat\w*-[\w-]{20,}", re.sub(r"\s+", "", s)) is not None)
    os.kill(pid, signal.SIGTERM)
    tok = re.search(r"sk-ant-oat\w*-[\w-]{20,}", re.sub(r"\s+", "", out2))
    if not tok:
        clean = re.sub(r"\*{4,}", "[kod]", re.sub(r"sk-ant-\S+", "***", out2))
        clean = re.sub(r"(\[kod\]\s*)+", "[kod] ", clean)
        clean = re.sub(r"[ \t]{3,}", " ", clean)
        print("CLAUDE ÇIKTISI:", clean[-3000:])
        tail = clean.strip()[-700:]
        notify.info(f"❌ Anahtar oluşturulamadı. Gönderdiğin kod {len(code)} karakterdi ('#' {'var' if '#' in code else 'yok'}).\n"
                    "Claude'un cevabı:\n" + (tail or "(boş)"))
        print(tail)
        sys.exit(1)
    token = re.sub(r"Store.*$", "", tok.group(0))        # ekrandaki "Store this token securely" yazısı yapışmasın
    from . import claude_creds
    try:
        saved = claude_creds.save(token)
    except Exception as e:
        print("depoya yazılamadı:", type(e).__name__)
        saved = False
    if saved:                                                  # 12 Ara: GitHub ayarlarına elle yapıştırma gerekmesin
        notify.info("✅ Claude bağlantısı yenilendi. Başka bir şey yapmana gerek yok; sıradaki videolar ve radar bunu kullanacak.")
        print("anahtar şifreli depoya yazıldı")
        return
    notify.info("✅ Anahtar hazır. GitHub → Settings → Secrets → Actions → New repository secret\n"
                "Ad: CLAUDE_CODE_OAUTH_TOKEN\nDeğer: aşağıdaki mesajın tamamı. Yapıştırdıktan sonra o mesajı SİL.\n"
                f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/settings/secrets/actions/new")
    notify.code(token)
    print("anahtar Telegram'a gönderildi")


if __name__ == "__main__":
    main()
