"""Sahne spec'i doğrulama + onarma + yedek (fallback) spec.
Küçük kusurlar ONARILIR (uzun yazı motor tarafından küçültülür/kısaltılır, sayı sınıra çekilir, hatalı eleman/sahne atılır);
yalnızca kurtarılamayan yapı SpecError fırlatır. Yapılan düzeltmeler WARN listesine yazılır."""
from . import standartlar

import re
WARN = []
SHORTS_MAX_SEC = 40  # Shorts tavanı (PromptLab tarzı: 30-40 sn)


TYPES = {"hook", "diagram", "compare", "steps", "fact", "outro", "s3d", "illus"}
ENVS = {"space", "ocean", "sky", "studio"}
K3D = {"planet", "sphere", "box", "cylinder", "cone", "pyramid", "torus", "particles", "orbitline", "arrow", "photo"}
PRESETS3D = {"earth", "mars", "venus", "jupiter", "saturn", "neptune", "ice", "moon", "rock", "sun", "lava"}
KINDS = {"rect", "circle", "poly", "line", "arrow", "dim", "label", "dot", "track", "wheelset", "wagon", "gear", "photo"}
COLORS = {"cyan", "amber", "white", "muted", "red", "green", "blue"}
FILLS = {"none", "solid", "hatch", "stones", "dots", "earth"}
LO, HI = -60, 960            # çizim alanı (900x1000) + küçük taşma payı


class SpecError(ValueError):
    pass


def _plain(s):
    return str(s).replace("*", "")


def _text(s, maxlen, what):
    if not isinstance(s, str) or not s.strip():
        raise SpecError(f"{what} boş olamaz")
    s = s.strip()
    if s.count("*") % 2:
        s = s.replace("*", "")
        WARN.append(f"{what}: eşleşmeyen * silindi")
    hard = int(maxlen * 1.6)                      # motor bu kadarını yazı boyutunu küçülterek sığdırır
    if len(_plain(s)) > hard:
        cut = _plain(s)[:hard].rsplit(" ", 1)[0]
        WARN.append(f"{what}: {len(_plain(s))} karakter, kısaltıldı")
        s = cut.rstrip(",.;:") + "…"
    return s


def _lines(v, n_lo, n_hi, maxlen, what):
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list) or len(v) < n_lo:
        raise SpecError(f"{what} en az {n_lo} satırlık liste olmalı")
    if len(v) > n_hi:
        WARN.append(f"{what}: {len(v)} satır, {n_hi}'e indirildi")
        v = v[:n_hi]
    return [_text(x, maxlen, f"{what}[{i}]") for i, x in enumerate(v)]


def _num(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SpecError(f"{what} sayı olmalı, gelen: {v!r}")
    if not (lo <= v <= hi):
        WARN.append(f"{what}: {v} -> {lo}..{hi} aralığına çekildi")
        v = min(hi, max(lo, v))
    return v


def _gear(el):
    """Dişli -> poly (dış çap r, diş sayısı); dönme için move.rot kullanılır."""
    import math
    x, y = float(el.get("x", 450)), float(el.get("y", 450))
    r = min(400.0, max(30.0, float(el.get("r", 120))))
    n = int(min(40, max(6, el.get("teeth", 16))))
    ro, ri, pts = r, r * (1 - 1.9 / n - 0.06), []
    for k in range(n):
        a = 2 * math.pi * k / n
        for f, rr in ((0.0, ri), (0.12, ro), (0.38, ro), (0.5, ri)):
            pts.append([round(x + rr * math.cos(a + f * 2 * math.pi / n), 1), round(y + rr * math.sin(a + f * 2 * math.pi / n), 1)])
    out = {k: v for k, v in el.items() if k not in ("x", "y", "r", "teeth")}
    out.update(k="poly", pts=pts)
    out.setdefault("fill", "solid")
    out.setdefault("depth", round(r * 0.45))
    return out


def _search(v, what):
    """Fotoğraf arama metni (Wikimedia Commons, İngilizce somut ifade)."""
    s = " ".join(str(v or "").replace("*", "").split())
    if len(s) < 3:
        raise SpecError(f"{what}: 'search' (≥3 karakter) gerekli")
    return s[:80]


def _element(el, i, dur):
    if isinstance(el, dict) and el.get("k") == "gear":
        el = _gear(el)
    if not isinstance(el, dict) or el.get("k") not in KINDS:
        raise SpecError(f"elements[{i}].k şunlardan biri olmalı: {sorted(KINDS)}")
    k, w = el["k"], f"elements[{i}]({el['k']})"
    out = {"k": k}
    if "c" in el:
        out["c"] = el["c"] if el["c"] in COLORS else "cyan"
    if "lc" in el and el["lc"] in COLORS:
        out["lc"] = el["lc"]
    if "fill" in el:
        out["fill"] = el["fill"] if el["fill"] in FILLS else "solid"
    out["at"] = _num(el.get("at", round(i * 0.35, 2)), 0, 8, f"{w}.at")
    out["at"] = min(out["at"], max(0, dur - 1.2))
    out["dur"] = _num(el.get("dur", 0.7), 0.01, 3, f"{w}.dur")
    if k == "photo":                                  # 2B fotoğraf kartı (ekran koordinatı: çizim alanı 900x1000, sol üst = 0,0)
        out["search"] = _search(el.get("search"), w)
        out["x"], out["y"] = _num(el.get("x", 520), LO, HI, f"{w}.x"), _num(el.get("y", 10), LO, HI, f"{w}.y")
        out["w"], out["h"] = _num(el.get("w", 360), 120, 900, f"{w}.w"), _num(el.get("h", 260), 100, 700, f"{w}.h")
        if "rot" in el:
            out["rot"] = _num(el["rot"], -10, 10, f"{w}.rot")
        return out
    if k == "rect":
        for f in ("x", "y"):
            out[f] = _num(el.get(f), LO, HI, f"{w}.{f}")
        for f in ("w", "h"):
            out[f] = _num(el.get(f), 1, 1000, f"{w}.{f}")
    elif k == "circle":
        out["x"], out["y"] = _num(el.get("x"), LO, HI, f"{w}.x"), _num(el.get("y"), LO, HI, f"{w}.y")
        out["r"] = _num(el.get("r"), 2, 500, f"{w}.r")
    elif k == "poly":
        pts = el.get("pts")
        if not isinstance(pts, list) or not (2 <= len(pts) <= 180):
            raise SpecError(f"{w}.pts 2-180 noktalı liste olmalı")
        out["pts"] = [[_num(p[0], LO, HI, f"{w}.pts x"), _num(p[1], LO, HI, f"{w}.pts y")] for p in pts]
        if el.get("open"):
            out["open"] = True
    elif k in ("line", "arrow", "dim"):
        for f in ("x1", "y1", "x2", "y2"):
            out[f] = _num(el.get(f), LO, HI, f"{w}.{f}")
        if el.get("dash"):
            out["dash"] = True
        if k == "dim" and el.get("text"):
            out["text"] = _text(el["text"], 30, f"{w}.text")
    elif k == "label":
        out["x"], out["y"] = _num(el.get("x"), LO, HI, f"{w}.x"), _num(el.get("y"), LO, HI, f"{w}.y")
        out["text"] = _text(el.get("text"), 26, f"{w}.text")
        if el.get("a") in ("l", "c", "r"):
            out["a"] = el["a"]
        if el.get("box"):
            out["box"] = True
        if "size" in el:
            out["size"] = _num(el["size"], 18, 44, f"{w}.size")
    elif k == "track":                              # hazır parça: balast + travers + 2 ray (UIC60), isteğe bağlı derz boşlukları
        out["x"], out["y"] = _num(el.get("x", 0), -300, HI, f"{w}.x"), _num(el.get("y", 500), LO, HI, f"{w}.y")
        out["w"] = _num(el.get("w", 900), 150, 1500, f"{w}.w")
        gaps = el.get("gaps") or []
        out["gaps"] = [_num(g, LO, HI, f"{w}.gaps") for g in gaps if isinstance(g, (int, float)) and not isinstance(g, bool)][:4]
        if "gapw" in el:
            out["gapw"] = _num(el["gapw"], 0, 40, f"{w}.gapw")
        for f in ("ballast", "sleepers"):
            if el.get(f) is False:
                out[f] = False
    elif k == "wagon":                              # hazır parça: yolcu vagonu (gövde, pencere bandı, iki boji)
        out["x"], out["y"] = _num(el.get("x", -100), -300, HI, f"{w}.x"), _num(el.get("y", 500), LO, HI, f"{w}.y")
        out["w"] = _num(el.get("w", 1000), 800, 1400, f"{w}.w")      # gerçek ölçekte vagon kesiti; kısa olursa küp gibi görünür
    elif k == "wheelset":                           # hazır parça: flanşlı iki tekerlek + aks, raya oturur; move.dx ile yuvarlanır
        out["x"], out["y"] = _num(el.get("x", 450), LO, HI, f"{w}.x"), _num(el.get("y", 500), LO, HI, f"{w}.y")
        out["r"] = _num(el.get("r", 90), 40, 200, f"{w}.r")
    elif k == "dot":
        out["x"], out["y"] = _num(el.get("x"), LO, HI, f"{w}.x"), _num(el.get("y"), LO, HI, f"{w}.y")
        if "r" in el:
            out["r"] = _num(el["r"], 3, 30, f"{w}.r")
    if k in ("circle", "poly", "line", "arrow", "dim", "dot") and "w" in el and k != "rect":
        out["w"] = _num(el["w"], 1, 16, f"{w}.w")
    if "lw" in el:
        out["lw"] = _num(el["lw"], 1, 16, f"{w}.lw")
    if k in ("rect", "circle", "poly") and "depth" in el:      # 3D kalınlık (varsayılan: sahneye göre)
        out["depth"] = _num(el["depth"], 10, 600, f"{w}.depth")
    mv = el.get("move")
    if isinstance(mv, dict):                       # hareket: kayma (dx,dy), dönme (rot derece), gidip-gelme (yoyo)
        m = {"dx": _num(mv.get("dx", 0), -900, 900, f"{w}.move.dx"), "dy": _num(mv.get("dy", 0), -900, 900, f"{w}.move.dy"),
             "rot": _num(mv.get("rot", 0), -1440, 1440, f"{w}.move.rot"),
             "at": _num(mv.get("at", out["at"] + out["dur"]), 0, 8, f"{w}.move.at"), "dur": _num(mv.get("dur", 1.5), 0.2, 7, f"{w}.move.dur")}
        if mv.get("yoyo"):
            m["yoyo"] = True
        out["move"] = m
    if k in ("track", "wheelset", "wagon") and "cant" in el:
        out["cant"] = _num(el["cant"], -15, 15, f"{w}.cant")
        if "cantAt" in el:
            out["cantAt"] = _num(el["cantAt"], 0, 8, f"{w}.cantAt")
    if k in ("track", "wheelset", "wagon") and "label" in el:
        out["label"] = _text(el["label"], 26, f"{w}.label")
    if k == "rect" and "label" in el:
        out["label"] = _text(el["label"], 26, f"{w}.label")
    if k in ("circle", "poly") and "label" in el:
        out["label"] = _text(el["label"], 26, f"{w}.label")
    return out


def _vec(v, what, lim=200):
    if not (isinstance(v, list) and len(v) == 3):
        raise SpecError(f"{what} [x,y,z] olmalı")
    return [_num(x, -lim, lim, what) for x in v]


def _obj3d(o, i, dur):
    if not isinstance(o, dict) or o.get("k") not in K3D:
        raise SpecError(f"k şunlardan biri olmalı: {sorted(K3D)}")
    out, w = {"k": o["k"]}, f"objects[{i}]"
    for key in ("r", "h", "r2", "tube", "ry"):
        if key in o:
            out[key] = _num(o[key], .02, 60, f"{w}.{key}")
    for key in ("pos", "rot", "from", "to"):
        if key in o:
            out[key] = _vec(o[key], f"{w}.{key}", 400 if key == "rot" else 200)
    if "size" in o:
        out["size"] = [_num(x, .02, 60, f"{w}.size") for x in _vec(o["size"], f"{w}.size")]
    if o["k"] == "planet":
        out["preset"] = o.get("preset") if o.get("preset") in PRESETS3D else "rock"
    if o.get("ringFade"):                               # halkanın sahne içinde silinmesi (Satürn)
        out["ringFade"] = True
    if o.get("ring") is False:
        out["ring"] = False
    if o["k"] == "particles":
        out["kind"] = o.get("kind") if o.get("kind") in ("stars", "bubbles", "dust", "snow") else "dust"
        out["n"] = int(_num(o.get("n", 500), 50, 3000, f"{w}.n"))
    if o["k"] == "photo":
        out["search"] = _search(o.get("search"), w)
        out["w"] = _num(o.get("w", 3), .3, 30, f"{w}.w")
    if o["k"] == "arrow" and not ("from" in out and "to" in out):
        raise SpecError("arrow için from ve to gerekli")
    if isinstance(o.get("c"), str) and (o["c"] in COLORS or (o["c"].startswith("#") and len(o["c"]) == 7)):
        out["c"] = o["c"]
    for key, lo, hi in (("spin", -720, 720), ("tilt", -90, 90), ("metal", 0, 1), ("rough", 0, 1), ("bob", 0, 3), ("at", 0, dur)):
        if key in o:
            out[key] = _num(o[key], lo, hi, f"{w}.{key}")
    for key in ("glow", "ring", "hero"):
        if key in o:
            out[key] = bool(o[key])
    if "label" in o:
        out["label"] = _text(o["label"], 26, f"{w}.label")
    if isinstance(o.get("move"), dict) and "to" in o["move"]:
        m = o["move"]
        out["move"] = {"to": _vec(m["to"], f"{w}.move.to"), "at": _num(m.get("at", 0), 0, dur, f"{w}.move.at"), "dur": _num(m.get("dur", 2), .2, dur, f"{w}.move.dur")}
    if isinstance(o.get("orbit"), dict):
        m = o["orbit"]
        out["orbit"] = {"r": _num(m.get("r", 4), .2, 100, f"{w}.orbit.r"), "speed": _num(m.get("speed", 30), -720, 720, f"{w}.orbit.speed"),
                        "phase": _num(m.get("phase", 0), -360, 360, f"{w}.orbit.phase")}
        if "center" in m:
            out["orbit"]["center"] = _vec(m["center"], f"{w}.orbit.center")
    if isinstance(o.get("grow"), dict):
        m = o["grow"]
        out["grow"] = {"from": _num(m.get("from", 0), 0, 50, f"{w}.grow.from"), "to": _num(m.get("to", 1), .01, 50, f"{w}.grow.to"),
                       "at": _num(m.get("at", 0), 0, dur, f"{w}.grow.at"), "dur": _num(m.get("dur", 1.5), .2, dur, f"{w}.grow.dur")}
    return out


def _parse3d(sc, out, w):
    out["env"] = sc.get("env") if sc.get("env") in ENVS else "space"
    objs = sc.get("objects")
    if not isinstance(objs, list):
        raise SpecError(f"{w}.objects liste olmalı")
    good = []
    for i, o in enumerate(objs[:16]):
        try:
            good.append(_obj3d(o, i, out["dur"]))
        except SpecError as ex:
            WARN.append(f"{w}.objects[{i}] atıldı: {ex}")
    if not any(o["k"] not in ("particles", "arrow", "orbitline", "photo") for o in good):
        raise SpecError(f"{w}: en az bir katı 3D nesne olmalı")
    out["objects"] = good
    cam = sc.get("camera")
    if isinstance(cam, dict):
        c = {}
        for key in ("pos", "look"):
            if key in cam:
                c[key] = _vec(cam[key], f"{w}.camera.{key}")
        if isinstance(cam.get("to"), dict):
            c["to"] = {k: _vec(cam["to"][k], f"{w}.camera.to.{k}") for k in ("pos", "look") if k in cam["to"]}
        if "orbit" in cam:
            c["orbit"] = _num(cam["orbit"], -360, 360, f"{w}.camera.orbit")
        if "fov" in cam:
            c["fov"] = _num(cam["fov"], 25, 90, f"{w}.camera.fov")
        if "at" in cam:
            c["at"] = _num(cam["at"], 0, out["dur"], f"{w}.camera.at")
        if "dur" in cam:
            c["dur"] = _num(cam["dur"], 0.2, out["dur"], f"{w}.camera.dur")
        if c:
            out["camera"] = c


def default_hook_visual():
    """Kanca sahnesinde tek hareketli kahraman (t=0'dan kamera yaklaşır, gezegen döner)."""
    return {
        "env": "space",
        "objects": [{"k": "planet", "preset": "rock", "r": 1.6, "pos": [0, 0, 0], "spin": 28}],
        "camera": {"pos": [0, 0.5, 5.5], "look": [0, 0, 0], "to": {"pos": [0, 0.3, 3.8]}, "at": 0, "dur": 2},
    }


def ensure_hook_visual(out):
    """Hook'ta 3D nesne yoksa varsayılan kahramanı yerleştir (ilk 2 sn hareket).
    validate() bunu otomatik eklemez: kanca daha sonra bg_photo alabilir; motor defaultHook3d ile tamamlar."""
    if out.get("type") != "hook" or out.get("objects") or out.get("bg_photo"):
        return out
    d = default_hook_visual()
    try:
        _parse3d(d, out, "hook.default")
    except SpecError as ex:
        WARN.append(f"varsayılan hook görseli atıldı: {ex}")
    return out


def _scene(sc, idx):
    if not isinstance(sc, dict) or sc.get("type") not in TYPES:
        raise SpecError(f"scenes[{idx}].type şunlardan biri olmalı: {sorted(TYPES)}")
    t, w = sc["type"], f"scenes[{idx}]({sc['type']})"
    out = {"type": t, "dur": _num(sc.get("dur", 3.6), 2.0, 7.5, f"{w}.dur")}
    if sc.get("say"):
        out["say"] = _text(sc["say"], 200, f"{w}.say")
    if t == "hook":
        out["lines"] = _lines(sc.get("lines"), 1, 4, 18, f"{w}.lines")
        if sc.get("sub") and not re.search(r"ÇİZİM|CIZIM|FIG\.?|NO\.\s*\d", str(sc["sub"]), re.I):   # çizim numarası istenmiyor (Serhat), kanca yazısına da biniyordu
            out["sub"] = _text(sc["sub"], 34, f"{w}.sub")
        _bg_prompt(sc, out)
        if sc.get("objects"):                         # 3D arka planlı kanca: ilk kare aksiyonla açılsın
            try:
                _parse3d(sc, out, w)
            except SpecError as ex:
                WARN.append(f"{w}: 3D arka plan atıldı: {ex}")
                for k in ("env", "objects", "camera"):
                    out.pop(k, None)
    elif t == "diagram":
        els = sc.get("elements")
        if not isinstance(els, list):
            raise SpecError(f"{w}.elements liste olmalı")
        good = []
        for i, e in enumerate(els[:40]):
            try:
                good.append(_element(e, i, out["dur"]))
            except SpecError as ex:
                WARN.append(f"{w}.elements[{i}] atıldı: {ex}")
        if sum(1 for e in good if e["k"] != "photo") < 2:
            raise SpecError(f"{w}: kullanılabilir en az 2 (fotoğraf dışı) eleman olmalı")
        out["elements"] = good
        out["caption"] = _lines(sc.get("caption"), 1, 2, 28, f"{w}.caption")
    elif t == "compare":
        for side in ("left", "right"):
            c = sc.get(side)
            if not isinstance(c, dict):
                raise SpecError(f"{w}.{side} nesne olmalı")
            if c.get("tone") not in ("good", "bad"):
                raise SpecError(f"{w}.{side}.tone 'good' veya 'bad' olmalı")
            out[side] = {"title": _text(c.get("title"), 24, f"{w}.{side}.title"), "tone": c["tone"],
                         "items": _lines(c.get("items"), 1, 3, 30, f"{w}.{side}.items")}
        if sc.get("caption"):
            out["caption"] = _lines(sc["caption"], 1, 2, 28, f"{w}.caption")
    elif t == "steps":
        out["items"] = _lines(sc.get("items"), 2, 4, 80, f"{w}.items")
        if sc.get("title"):
            out["title"] = _text(sc["title"], 30, f"{w}.title")
        if sc.get("caption"):
            out["caption"] = _lines(sc["caption"], 1, 2, 28, f"{w}.caption")
    elif t == "fact":
        out["big"] = _lines(sc.get("big"), 1, 2, 14, f"{w}.big")
        out["text"] = _text(sc.get("text"), 120, f"{w}.text")
    elif t == "illus":                                  # yapay zekâ illüstrasyonu (fabrika/illus.py üretir, src'yi doldurur)
        pr = str(sc.get("prompt", "")).strip()
        if len(pr) < 10:
            raise SpecError(f"{w}.prompt (İngilizce görsel tarifi) gerekli")
        out["prompt"] = pr[:500]
        out["motion"] = sc.get("motion") if sc.get("motion") in ("zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up") else "zoom_in"
        if sc.get("src"):
            out["src"] = str(sc["src"])
        if sc.get("caption"):
            out["caption"] = _lines(sc["caption"], 1, 2, 28, f"{w}.caption")
        _stock(sc, out)
    elif t == "s3d":
        _parse3d(sc, out, w)
        if sc.get("caption"):
            out["caption"] = _lines(sc["caption"], 1, 2, 28, f"{w}.caption")
    elif t == "outro":
        if sc.get("text"):
            out["text"] = _text(sc["text"], 80, f"{w}.text")
        _bg_prompt(sc, out)
        if sc.get("objects"):                         # 3D arka planlı kapanış: son sahne boş/durağan kalmasın
            try:
                _parse3d(sc, out, w)
            except SpecError as ex:
                WARN.append(f"{w}: 3D arka plan atıldı: {ex}")
                for k in ("env", "objects", "camera"):
                    out.pop(k, None)
    bg = sc.get("bg_photo") or sc.get("photo")           # fotoğraflı arka plan (hook / diagram / compare / fact); 3D arka planlı sahnede yok sayılır
    if bg and t in ("hook", "diagram", "compare", "fact") and not out.get("objects"):
        try:
            out["bg_photo"] = _search(bg, f"{w}.bg_photo")
        except SpecError as ex:
            WARN.append(f"{w}: bg_photo atıldı: {ex}")
    return out


def _bg_prompt(sc, out):
    """Kanca/kapanışta yapay zekâ görseli arka plan ("prompt"): illus.py üretir ve bg_src'yi doldurur. Görsel varken 3D arka plan kullanılmaz
    (30 Kas izleyici eleştirisi: düz beyaz küre / dişli ikonu yerine konunun kendisi görünsün)."""
    pr = str(sc.get("prompt", "")).strip()
    if len(pr) >= 10:
        out["prompt"] = pr[:500]
        out["motion"] = sc.get("motion") if sc.get("motion") in ("zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up") else "zoom_in"
        for k in ("env", "objects", "camera"):
            sc.pop(k, None)
    if sc.get("bg_src"):
        out["bg_src"] = str(sc["bg_src"])
    _stock(sc, out)


def _stock(sc, out):
    """Gerçek stok video sorgusu ("stock", stock.py doldurur) ve çıkarılmış kareler korunur."""
    q = str(sc.get("stock") or "").strip()
    if 3 <= len(q) <= 60:
        out["stock"] = q
    if isinstance(sc.get("frames"), list) and sc["frames"]:
        out["frames"] = [str(x) for x in sc["frames"]][:400]
        out["fps_v"] = int(sc.get("fps_v") or 30)
    if sc.get("t0f"):
        out["t0f"] = float(sc["t0f"])
    if sc.get("gecmis"):                                   # anlatılan geçmiş: motor eski film görünümü verir (sepya, titreme)
        out["gecmis"] = True
    bilgi = str(sc.get("bilgi") or "").strip()
    if 2 <= len(bilgi) <= 48:                              # belgesel bilgi kartı (lower-third): kritik rakam/yıl/yer
        out["bilgi"] = bilgi


def validate(spec, require_diagram=True):
    """Temizlenmiş spec döndürür; geçersizse SpecError."""
    if not isinstance(spec, dict) or not isinstance(spec.get("scenes"), list):
        raise SpecError("spec bir nesne olmalı ve 'scenes' listesi içermeli")
    del WARN[:]
    scenes = []
    for i, sc in enumerate(spec["scenes"][:standartlar.RITIM["max_sahne"]]):
        try:
            scenes.append(_scene(sc, i))
        except SpecError as ex:
            WARN.append(f"scenes[{i}] atıldı: {ex}")
    if len(scenes) < 3:
        raise SpecError("en az 3 kullanılabilir sahne olmalı")
    if scenes[0]["type"] != "hook" or scenes[-1]["type"] != "outro":
        raise SpecError("ilk sahne 'hook', son sahne 'outro' olmalı")
    if require_diagram and not any(s["type"] in ("diagram", "s3d", "illus") for s in scenes):
        raise SpecError("en az bir 'diagram' sahnesi olmalı")
    total = sum(s["dur"] for s in scenes)
    if total > SHORTS_MAX_SEC:
        k = SHORTS_MAX_SEC / total
        for sc in scenes:
            sc["dur"] = round(max(2.0, sc["dur"] * k), 2)
        WARN.append(f"toplam süre {total:.1f} sn, {SHORTS_MAX_SEC}'e sığdırıldı")
    out = {"brand_id": spec.get("brand_id", "hat_atolyesi"), "scenes": scenes, "warnings": list(WARN)}
    if spec.get("muzik") in ("dogu", "antik", "bati", "doga", "modern"):    # belgesel müziğinin dizisi (music.make_cinema)
        out["muzik"] = spec["muzik"]
    if spec.get("loop") in ("punchline", "gorsel"):       # bitiş modu (standartlar.BITIS): punchline | gorsel (son kare ≈ ilk kare)
        out["loop"] = spec["loop"]
    if spec.get("look") in ("realistic", "classic"):      # görünüm anahtarı (fabrika/look.py) doğrulamadan geçsin
        out["look"] = spec["look"]
    return out


def fallback_spec(idea, brand_id="hat_atolyesi", lang="tr"):
    """Claude'un sahneleri kullanılamazsa: başlık + maddeler + kapanış. Her zaman geçerli ve render edilebilir."""
    lines, cur = [], ""
    for w in str(idea.get("title", "Bilgi")).replace("*", "").split():
        t = f"{cur} {w}".strip()
        if len(t) > 18 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    lines = [l[:18] for l in lines[:4]] or ["Bilgi"]
    pts = [p.strip()[:80] for p in idea.get("points", []) if isinstance(p, str) and p.strip()][:4]
    scenes = [{"type": "hook", "dur": 3.2, "lines": lines, "say": str(idea.get("title", ""))[:200]}]
    if len(pts) >= 2:
        scenes.append({"type": "steps", "dur": round(2.0 + 1.6 * len(pts), 1), "title": "In short" if lang == "en" else "Kısaca", "items": pts, "say": " ".join(pts)[:200]})
    else:
        scenes.append({"type": "fact", "dur": 4.0, "big": ["So why?" if lang == "en" else "Peki neden?"], "text": (pts[0] if pts else str(idea.get("title", "")))[:120]})
    scenes.append({"type": "outro", "dur": 3.2, "text": str(idea.get("title", ""))[:80]})
    return {"brand_id": brand_id, "scenes": scenes, "lang": lang}
