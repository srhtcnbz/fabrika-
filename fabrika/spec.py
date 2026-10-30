"""Sahne spec'i doğrulama + yedek (fallback) spec. Claude'un yazdığı JSON'a asla güvenmeyiz:
bozuk/taşan/uzun bir şey gelirse SpecError fırlatılır, ideas.py bir kez düzelttirir, olmazsa yedek şablon kullanılır."""

TYPES = {"hook", "diagram", "compare", "steps", "fact", "outro"}
KINDS = {"rect", "circle", "poly", "line", "arrow", "dim", "label", "dot"}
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
    if len(_plain(s)) > maxlen:
        raise SpecError(f"{what} en fazla {maxlen} karakter olmalı (şu an {len(_plain(s))}): {s!r}")
    if s.count("*") % 2:
        raise SpecError(f"{what} içindeki * işaretleri eşleşmiyor: {s!r}")
    return s.strip()


def _lines(v, n_lo, n_hi, maxlen, what):
    if not isinstance(v, list) or not (n_lo <= len(v) <= n_hi):
        raise SpecError(f"{what} {n_lo}-{n_hi} satırlık liste olmalı")
    return [_text(x, maxlen, f"{what}[{i}]") for i, x in enumerate(v)]


def _num(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (lo <= v <= hi):
        raise SpecError(f"{what} {lo}..{hi} arasında bir sayı olmalı, gelen: {v!r}")
    return v


def _element(el, i, dur):
    if not isinstance(el, dict) or el.get("k") not in KINDS:
        raise SpecError(f"elements[{i}].k şunlardan biri olmalı: {sorted(KINDS)}")
    k, w = el["k"], f"elements[{i}]({el['k']})"
    out = {"k": k}
    if "c" in el:
        if el["c"] not in COLORS:
            raise SpecError(f"{w}.c renkleri: {sorted(COLORS)}")
        out["c"] = el["c"]
    if "lc" in el and el["lc"] in COLORS:
        out["lc"] = el["lc"]
    if "fill" in el:
        if el["fill"] not in FILLS:
            raise SpecError(f"{w}.fill değerleri: {sorted(FILLS)}")
        out["fill"] = el["fill"]
    out["at"] = _num(el.get("at", round(i * 0.35, 2)), 0, 8, f"{w}.at")
    out["at"] = min(out["at"], max(0, dur - 1.2))
    out["dur"] = _num(el.get("dur", 0.7), 0.01, 3, f"{w}.dur")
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
        if not isinstance(pts, list) or not (2 <= len(pts) <= 20):
            raise SpecError(f"{w}.pts 2-20 noktalı liste olmalı")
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
    elif k == "dot":
        out["x"], out["y"] = _num(el.get("x"), LO, HI, f"{w}.x"), _num(el.get("y"), LO, HI, f"{w}.y")
        if "r" in el:
            out["r"] = _num(el["r"], 3, 30, f"{w}.r")
    if k in ("circle", "poly", "line", "arrow", "dim", "dot") and "w" in el and k != "rect":
        out["w"] = _num(el["w"], 1, 16, f"{w}.w")
    if "lw" in el:
        out["lw"] = _num(el["lw"], 1, 16, f"{w}.lw")
    if k == "rect" and "label" in el:
        out["label"] = _text(el["label"], 26, f"{w}.label")
    if k in ("circle", "poly") and "label" in el:
        out["label"] = _text(el["label"], 26, f"{w}.label")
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
        if sc.get("sub"):
            out["sub"] = _text(sc["sub"], 34, f"{w}.sub")
    elif t == "diagram":
        els = sc.get("elements")
        if not isinstance(els, list) or not (2 <= len(els) <= 26):
            raise SpecError(f"{w}.elements 2-26 elemanlı liste olmalı")
        out["elements"] = [_element(e, i, out["dur"]) for i, e in enumerate(els)]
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
    elif t == "outro":
        if sc.get("text"):
            out["text"] = _text(sc["text"], 80, f"{w}.text")
        if sc.get("cta"):
            out["cta"] = _text(sc["cta"], 16, f"{w}.cta")
    return out


def validate(spec, require_diagram=True):
    """Temizlenmiş spec döndürür; geçersizse SpecError."""
    if not isinstance(spec, dict) or not isinstance(spec.get("scenes"), list):
        raise SpecError("spec bir nesne olmalı ve 'scenes' listesi içermeli")
    scenes = [_scene(s, i) for i, s in enumerate(spec["scenes"])]
    if not (3 <= len(scenes) <= 9):
        raise SpecError("3-9 sahne olmalı")
    if scenes[0]["type"] != "hook" or scenes[-1]["type"] != "outro":
        raise SpecError("ilk sahne 'hook', son sahne 'outro' olmalı")
    if require_diagram and not any(s["type"] == "diagram" for s in scenes):
        raise SpecError("en az bir 'diagram' sahnesi olmalı")
    total = sum(s["dur"] for s in scenes)
    if total > 45:
        raise SpecError(f"toplam süre en fazla 45 sn olmalı (şu an {total:.1f})")
    return {"brand_id": spec.get("brand_id", "hat_atolyesi"), "scenes": scenes}


def fallback_spec(idea, brand_id="hat_atolyesi"):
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
    scenes = [{"type": "hook", "dur": 3.2, "lines": lines, "sub": "HAT ATÖLYESİ", "say": str(idea.get("title", ""))[:200]}]
    if len(pts) >= 2:
        scenes.append({"type": "steps", "dur": round(2.0 + 1.6 * len(pts), 1), "title": "Kısaca", "items": pts, "say": " ".join(pts)[:200]})
    else:
        scenes.append({"type": "fact", "dur": 4.0, "big": ["Peki neden?"], "text": (pts[0] if pts else str(idea.get("title", "")))[:120]})
    scenes.append({"type": "outro", "dur": 3.2, "text": "Sıradaki konu için takip et.", "say": "Sıradaki konu için takip et."})
    return {"brand_id": brand_id, "scenes": scenes}
