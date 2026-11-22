"""Aşama süreleri: Actions günlüğünde hangi adımın ne kadar sürdüğü görünsün (aşama başına tek başlangıç/bitiş)."""
import time
from contextlib import contextmanager


@contextmanager
def phase(name):
    t0 = time.monotonic()
    print(f"phase start: {name}", flush=True)
    try:
        yield
    finally:
        print(f"phase end: {name} ({time.monotonic() - t0:.1f}s)", flush=True)
