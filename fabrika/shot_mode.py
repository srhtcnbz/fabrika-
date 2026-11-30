"""Kare yakalama yöntemi: CDP (Page.captureScreenshot) varsayılan, Playwright screenshot eski yol.

Ölçüm (GPU'suz, 24 kare): Playwright ~0.27 sn/kare, CDP ~0.22 sn/kare (%14-23 hızlı); çizim (draw) tek başına ~0.17 sn.
`FABRIKA_SHOT=pw` eski yola döner."""
import os


def resolve_mode(env=None):
    """'cdp' (varsayılan) ya da 'pw' (FABRIKA_SHOT=pw/playwright/0/off/eski)."""
    v = (os.environ.get("FABRIKA_SHOT", "") if env is None else env or "").strip().lower()
    return "pw" if v in ("pw", "playwright", "0", "off", "eski", "old") else "cdp"


def cdp_params(quality=97):
    return {"format": "jpeg", "quality": int(quality), "optimizeForSpeed": True}
