"""Kare aralığı bölme ve işçi sayısı çözümü (saf yardımcı; Playwright gerektirmez, test edilebilir)."""
import os

DEFAULT_MAX_WORKERS = 4          # ubuntu-latest 4 vCPU


def resolve_workers(env=None, cpus=None, n_frames=None):
    """FABRIKA_RENDER_WORKERS (tamsayı >= 1) verilmişse o; yoksa min(CPU, 4). 1 = paralellik kapalı.
    Geçersiz değer -> varsayılan. Kare sayısından fazla işçi olmaz."""
    env = os.environ if env is None else env
    cpus = cpus or os.cpu_count() or 1
    raw = str(env.get("FABRIKA_RENDER_WORKERS", "")).strip()
    try:
        w = int(raw) if raw else min(cpus, DEFAULT_MAX_WORKERS)
    except ValueError:
        w = min(cpus, DEFAULT_MAX_WORKERS)
    w = max(1, w)
    if n_frames is not None:
        w = max(1, min(w, n_frames))
    return w


def split_ranges(n, workers):
    """[0, n) aralığını en fazla `workers` ardışık, birbirine yakın uzunlukta (start, end) parçaya böler.
    Boş parça üretmez; parçalar birleşince tam [0, n) olur."""
    if n <= 0:
        return []
    workers = max(1, min(int(workers), n))
    base, extra = divmod(n, workers)
    out, s = [], 0
    for k in range(workers):
        e = s + base + (1 if k < extra else 0)
        out.append((s, e))
        s = e
    return out
