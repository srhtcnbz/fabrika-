"""Kare hızı çözümü (saf yardımcı; Playwright gerektirmez, böylece test edilebilir)."""
DEFAULT_FPS = 30


def resolve_fps(spec):
    """spec["fps"] (video.py kanalın video.fps'ini buraya kopyalar) geçerli 1-60 tamsayıysa o, yoksa 30."""
    try:
        f = int((spec or {}).get("fps") or DEFAULT_FPS)
    except (TypeError, ValueError):
        return DEFAULT_FPS
    return f if 1 <= f <= 60 else DEFAULT_FPS
