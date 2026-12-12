"""Uzun sahneleri iki çekime böler (seslendirmeden SONRA: süreler kesinleşmiş).
Neden: kalite denetimi ortalama çekimi 5,2 sn ölçtü (hedef 2-5), izleyici durağan çekimde kaydırıyor.
s3d: ikinci çekim aynı sahne, farklı kamera açısı (engine3d sc.shot == 2), nesne animasyonu kaldığı yerden sürer (t0).
illus: ikinci çekim aynı görsel, farklı kamera hareketi. Ses dokunulmaz: iki çekimin süresi toplamı eski süreye eşit."""
import copy

MAX_SHOT = 4.6
MIN_PART = 1.8
_NEXT_MOTION = {"zoom_in": "pan_left", "zoom_out": "pan_right", "pan_left": "zoom_out", "pan_right": "zoom_in", "pan_up": "zoom_out"}


def _split_at(sc):
    """Kelime sınırında, ortaya en yakın kesme noktası (sn). Uygun yer yoksa None."""
    dur, words = float(sc["dur"]), sc.get("words") or []
    cands = [w[1] for w in words[:-1]] or [dur / 2]
    cands = [c for c in cands if MIN_PART <= c <= dur - MIN_PART]
    return min(cands, key=lambda c: abs(c - dur / 2)) if cands else None


def split_long(spec):
    from .standartlar import sinema
    out, n, cin = [], 0, sinema(spec)
    for sc in spec["scenes"]:
        if sc.get("type") not in ("s3d", "illus") or float(sc.get("dur", 0)) <= MAX_SHOT or sc.get("shot") or (cin and (sc.get("frames") or sc.get("cine_path"))):
            out.append(sc)
            continue
        cut = _split_at(sc)
        if cut is None:
            out.append(sc)
            continue
        a, b = copy.deepcopy(sc), copy.deepcopy(sc)
        a["dur"], b["dur"] = round(cut, 3), round(float(sc["dur"]) - cut, 3)
        ws = sc.get("words") or []
        a["words"] = [w for w in ws if (w[0] + w[1]) / 2 < cut]
        b["words"] = [[round(w[0] - cut, 3), round(w[1] - cut, 3), w[2]] for w in ws if (w[0] + w[1]) / 2 >= cut]
        a["shot"], b["shot"] = 1, 2
        b.pop("say", None)
        if sc["type"] == "s3d":
            b["t0"] = round(cut, 3)                        # nesneler kaldığı yerden
            if isinstance(b.get("camera"), dict):
                b["camera"] = {k: v for k, v in b["camera"].items() if k not in ("at", "dur")}
        else:
            b["motion"] = _NEXT_MOTION.get(sc.get("motion", "zoom_in"), "zoom_out")
            if sc.get("frames"):
                b["t0f"] = round(float(sc.get("t0f", 0)) + cut, 3)   # stok video kaldığı yerden devam
        out += [a, b]
        n += 1
    spec["scenes"] = out
    if n:
        print(f"çekim bölme: {n} uzun sahne ikiye bölündü")
    return n
