"""Kare yakalama yöntemi: CDP (Page.captureScreenshot) varsayılan, Playwright screenshot eski yol.

Ölçüm (GPU'suz, 24 kare): Playwright ~0.27 sn/kare, CDP ~0.22 sn/kare (%14-23 hızlı); çizim (draw) tek başına ~0.17 sn.
`FABRIKA_SHOT=pw` eski yola döner."""
import os


def resolve_mode(env=None):
    """'cdp' (varsayılan) ya da 'pw' (FABRIKA_SHOT=pw/playwright/0/off/eski)."""
    v = (os.environ.get("FABRIKA_SHOT", "") if env is None else env or "").strip().lower()
    return "pw" if v in ("pw", "playwright", "0", "off", "eski", "old") else "cdp"


def use_canvas(env=None):
    """Tek IPC çağrısında doğrudan <canvas>.toDataURL yakalama (varsayılan açık; geri alma: FABRIKA_CANVAS_SHOT=0 veya FABRIKA_SHOT=cdp/pw)."""
    e = os.environ if env is None else env
    shot = str(e.get("FABRIKA_SHOT", "")).strip().lower()
    if shot in ("cdp", "pw", "playwright", "0", "off", "eski", "old"):
        return False
    v = str(e.get("FABRIKA_CANVAS_SHOT", "1")).strip().lower()
    return v not in ("0", "false", "no", "off")


def cdp_params(quality=97):
    return {"format": "jpeg", "quality": int(quality), "optimizeForSpeed": True}
