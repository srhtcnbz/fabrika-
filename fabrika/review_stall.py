"""Öz denetim turlarında durağanlık: puan bir önceki turdan yükselmediyse sonraki tur beklenen kazancı vermez.

Gözlem (Actions 30 Kas): puan turları [5, 5, 5] ve [6, 6]; her ek tur ~20-25 sn LLM + illüstrasyon/önizleme maliyeti.
`FABRIKA_REVIEW_STALL=0` eski davranışa (hep review_rounds tur) döner."""
import os


def enabled(env=None):
    v = (os.environ.get("FABRIKA_REVIEW_STALL", "") if env is None else env or "").strip().lower()
    return v not in ("0", "off", "false", "hayir", "eski")


def stalled(scores, min_rounds=2):
    """scores: tur puanları. En az `min_rounds` puan var ve sonuncu öncekinden yüksek değilse True."""
    s = [x for x in (scores or []) if isinstance(x, (int, float))]
    return len(s) >= min_rounds and s[-1] <= s[-2]
