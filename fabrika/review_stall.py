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


def pending_images(spec):
    """Düzeltmeden sonra yeniden üretilmesi gereken illüstrasyon sayısı (src'si silinmiş illus sahneleri)."""
    return sum(1 for sc in (spec or {}).get("scenes", []) if sc.get("type") == "illus" and not sc.get("src"))


def slow_enabled(env=None):
    v = (os.environ.get("FABRIKA_REVIEW_SLOW", "") if env is None else env or "").strip().lower()
    return v not in ("0", "off", "false", "hayir", "eski")


def skip_fix(scores, fixed_spec, slow_images, min_images=2):
    """Yavaş görsel sağlayıcıda (Cloudflare kotası bitti, Pollinations ~45-53 sn/görsel) puanı yükselmeyen turun düzeltmesini uygulama.
    Gözlem (Actions 1 Ara, 35 dk): [5, 5] turunun 2. düzeltmesi ~8 dk görsel üretti, puan yine yükselmedi."""
    return bool(slow_images) and stalled(scores) and pending_images(fixed_spec) >= min_images


def gate_enabled(env=None):
    v = (os.environ.get("FABRIKA_GATE_SLOW", "") if env is None else env or "").strip().lower()
    return v not in ("0", "off", "false", "hayir", "eski")


def needs_retry(score, bar, slow_images, floor=4):
    """Kalite kapısı: puan hedefin altındaysa yeni fikir denenir. Yavaş görsel sağlayıcıda yeni fikir ~15-20 dk görsel demek;
    denetçi ±1 oynadığı için yalnız 1 puanlık açık (ve puan >= floor) tolere edilir. Gözlem (Actions 2 Ara 11:30, 34 dk): 4/10 < 5 -> yeni fikir -> 5/10."""
    if not bar or score is None or score >= bar:
        return False
    if slow_images and gate_enabled() and score >= floor and bar - score <= 1:
        return False
    return True
