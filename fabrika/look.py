"""Görsel görünüm anahtarı: "realistic" (varsayılan, ışık/doku/ton ayarı) veya "classic" (eski blueprint çizimi).
Saf yardımcı: Playwright gerektirmez."""
import os

LOOKS = ("realistic", "classic")
DEFAULT_LOOK = "realistic"


def _norm(v):
    v = str(v or "").strip().lower()
    return v if v in LOOKS else None


def resolve_look(spec=None, brand=None, env=None):
    """Öncelik: FABRIKA_LOOK env > spec["look"] > brand["theme"]["look"] > "realistic". Geçersiz değer atlanır."""
    env = os.environ if env is None else env
    theme = (brand or {}).get("theme") or {}
    for cand in (env.get("FABRIKA_LOOK"), (spec or {}).get("look"), theme.get("look")):
        n = _norm(cand)
        if n:
            return n
    return DEFAULT_LOOK
