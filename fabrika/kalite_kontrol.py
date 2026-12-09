"""Üretim SONRASI otomatik kalite kontrol: ffprobe + ffmpeg ile mp4'ü ölçer, fabrika/standartlar.py eşikleriyle karşılaştırır.

  python -m fabrika.kalite_kontrol video.mp4 [--spec spec.json] [--json rapor.json] [--uyari-yeter]

Çıkış kodu: 0 = zorunlu kuralların hepsi geçti, 1 = en az bir zorunlu kural başarısız, 2 = ölçüm hatası.
"tavsiye" seviyesindeki ihlaller yalnızca UYARI'dır. Ölçüm yöntemleri rapor.md "olcum_notlari" ile aynıdır:
YDIF: fps=10,scale=180:-2,signalstats | kesim: select=gt(scene,0.12) (0.5 sn içindekiler tekilleştirilir) |
ses: ebur128 (LUFS/LRA/true peak), astats 0.1 sn RMS, silencedetect."""
import argparse, json, math, os, re, shutil, subprocess, sys
from . import standartlar as S

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None


def _ffmpeg_exe():
    p = shutil.which("ffmpeg")
    if p:
        return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _ffprobe_exe():
    return shutil.which("ffprobe")


def _run(args, binary=None):
    r = subprocess.run([binary or _ffmpeg_exe(), "-hide_banner", "-nostats", *args], capture_output=True, text=True)
    return r.stdout + "\n" + r.stderr, r.returncode


# ------------------------------------------------------------------ ölçümler
def probe(path):
    """ffprobe (yoksa ffmpeg -i çıktısı) -> dict(width,height,fps,duration,vcodec,acodec,has_audio)."""
    fp = _ffprobe_exe()
    if fp:
        r = subprocess.run([fp, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], capture_output=True, text=True)
        j = json.loads(r.stdout or "{}")
        v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
        a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
        num, _, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1").partition("/")
        fps = float(num) / float(den or 1) if float(den or 1) else 0.0
        return dict(width=int(v.get("width", 0)), height=int(v.get("height", 0)), fps=fps, vcodec=v.get("codec_name"),
                    acodec=a.get("codec_name") if a else None, has_audio=a is not None,
                    duration=float(j.get("format", {}).get("duration") or v.get("duration") or 0))
    out, _ = _run(["-i", path])
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    d = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    mv = re.search(r"Video: (\w+).*?, (\d+)x(\d+)", out)
    mf = re.search(r"([\d.]+) fps", out)
    return dict(width=int(mv[2]) if mv else 0, height=int(mv[3]) if mv else 0, fps=float(mf[1]) if mf else 0.0,
                vcodec=mv[1] if mv else None, acodec="?" if "Audio:" in out else None, has_audio="Audio:" in out, duration=d)


def motion(path):
    """10 fps, 180 px, signalstats YDIF -> [(t, ydif)]"""
    out, _ = _run(["-i", path, "-an", "-vf", "fps=10,scale=180:-2,signalstats,metadata=mode=print:file=-", "-f", "null", "-"])
    pts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", out)]
    yd = [float(x) for x in re.findall(r"lavfi\.signalstats\.YDIF=([\d.]+)", out)]
    return list(zip(pts, yd))


def cuts(path, thr=None):
    """select=gt(scene,thr) kesim zamanları; 0.5 sn içindekiler tekilleştirilir."""
    thr = S.RITIM["kesim_sahne_esigi"] if thr is None else thr
    out, _ = _run(["-i", path, "-an", "-vf", f"scale=180:-2,select='gt(scene,{thr})',metadata=mode=print:file=-", "-f", "null", "-"])
    ts = sorted(float(x) for x in re.findall(r"pts_time:([\d.]+)", out))
    res = []
    for t in ts:
        if not res or t - res[-1] >= S.RITIM["kesim_tekillestirme_s"]:
            res.append(t)
    return res


def loudness(path):
    out, _ = _run(["-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = out[out.rfind("Summary:"):] if "Summary:" in out else ""
    g = lambda pat: (lambda m: float(m[1]) if m else None)(re.search(pat, tail))
    return dict(lufs=g(r"I:\s+(-?[\d.]+)\s+LUFS"), lra=g(r"LRA:\s+(-?[\d.]+)\s+LU"), true_peak=g(r"Peak:\s+(-?[\d.]+)\s+dBFS"))


def silences(path):
    s = S.SES
    out, _ = _run(["-i", path, "-vn", "-af", f"silencedetect=noise={s['sessizlik_gurultu_db']}dB:d={s['sessizlik_tespit_s']}", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", out)]


def rms_curve(path):
    """0.1 sn pencerelerde RMS (dBFS) -> list. -inf yerine -120."""
    n = int(44100 * S.SES["rms_pencere_s"])
    out, _ = _run(["-i", path, "-vn", "-af", f"aresample=44100,asetnsamples=n={n}:p=0,astats=metadata=1:reset=1,ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"])
    vals = []
    for x in re.findall(r"RMS_level=(-?[\d.]+|-inf|inf)", out):
        vals.append(-120.0 if "inf" in x else max(-120.0, float(x)))
    return vals


def _gray_frame(path, t, size=64):
    out = subprocess.run([_ffmpeg_exe(), "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", path, "-frames:v", "1", "-vf", f"scale={size}:{size},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(out, np.uint8).astype(float) if np is not None and len(out) == size * size else None


def first_last_mae(path, duration):
    a, b = _gray_frame(path, 0), _gray_frame(path, max(duration - 0.1, 0))
    if a is None or b is None:
        return None
    return float(np.abs(a - b).mean())


# ------------------------------------------------------------------ değerlendirme
# cekim_suresi: sinemada sahneler çapraz geçişle bağlanır, kesim dedektörü geçişi görmez ("ort çekim 7.8 sn" sayıyordu, 9 Ara önizleme).
# Sahne başına süre tavanı spec denetiminde (standartlar.kontrol_spec, SINEMA_CEKIM_MAX_S) zorunlu kalır.
HAREKET_KURALLARI = {"ilk_kare_hareket", "saniye_hareket", "kamera_hareketi", "merak_dongusu", "doruk", "ses_vurus", "sahne_cesitliligi", "cekim_suresi"}


def _sonuc(id_, ok, deger, esik, mesaj=""):
    sev = S.SEVIYE[id_]
    durum = "gecti" if ok else ("basarisiz" if sev == "zorunlu" else "uyari")
    return dict(id=id_, seviye=sev, durum=durum, deger=deger, esik=esik, mesaj=mesaj)


def _per_second(m, dur):
    n = max(1, int(math.floor(dur)))
    bins = [[] for _ in range(n)]
    for t, y in m:
        bins[min(int(t), n - 1)].append(y)
    return [sum(b) / len(b) if b else 0.0 for b in bins]


def olc(path, spec=None):
    """Tüm ölçümler + kural sonuçları. spec verilirse kontrol_spec bulguları da eklenir."""
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    pr = probe(path)
    dur = pr["duration"]
    R, H, K, B, Se = S.RITIM, S.HAREKET, S.KANCA, S.BITIS, S.SES
    res, ham = [], dict(probe=pr)

    f = S.FORMAT
    res.append(_sonuc("format_9x16", pr["width"] == f["width"] and pr["height"] == f["height"] and pr["fps"] >= f["fps_min"] - 0.01 and pr["vcodec"] == "h264" and bool(pr["has_audio"]),
                      f"{pr['width']}x{pr['height']} {pr['fps']:.1f}fps {pr['vcodec']}/{pr['acodec']}", f"{f['width']}x{f['height']} >={f['fps_min']}fps h264+ses"))
    sd = S.SURE
    res.append(_sonuc("sure", sd["hedef_min_s"] <= dur <= sd["max_s"] and True, f"{dur:.2f} sn", f"{sd['hedef_min_s']}-{sd['hedef_max_s']} hedef, <= {sd['max_s']}",
                      "hedef üstü" if sd["hedef_max_s"] < dur <= sd["max_s"] else ""))

    m = motion(path)
    ham["hareket_ornek"] = len(m)
    ps = _per_second(m, dur)
    ham["hareket_saniye"] = [round(x, 2) for x in ps]
    ort = sum(y for _, y in m) / len(m) if m else 0.0
    ilk1 = ps[0] if ps else 0.0
    ilk3 = sum(ps[:3]) / max(1, len(ps[:3]))
    res.append(_sonuc("ilk_kare_hareket", ilk1 >= H["ydif_ilk1s_min"] and ilk3 >= H["ydif_ilk3s_ort_min"],
                      f"ilk1s={ilk1:.1f} ilk3s={ilk3:.1f}", f"ilk1s>={H['ydif_ilk1s_min']}, ilk3s>={H['ydif_ilk3s_ort_min']}"))
    uyum = sum(1 for x in ps if x >= H["ydif_sn_min"]) / max(1, len(ps))
    res.append(_sonuc("saniye_hareket", uyum >= H["ydif_sn_uyum_orani"] and ort >= H["ydif_ort_min"],
                      f"sn>={H['ydif_sn_min']}: %{uyum * 100:.0f}, ort={ort:.1f}", f"%{H['ydif_sn_uyum_orani'] * 100:.0f} saniye >= {H['ydif_sn_min']}, ort >= {H['ydif_ort_min']}"))
    minmov = min(ps) if ps else 0
    res.append(_sonuc("kamera_hareketi", ilk1 >= H["ydif_sn_min"] and minmov > 0.5, f"min saniye YDIF={minmov:.2f}", "her çekimde sürekli hareket (YDIF çapraz kontrol)"))

    # tepe: her 8 sn'lik pencerede ort*1.5 üstü en az bir saniye
    if ps and ort > 0:
        pen = H["tepe_pencere_s"]
        eksik = [i * pen for i in range(max(1, math.ceil(len(ps) / pen))) if not any(x >= ort * H["tepe_esigi_kat"] for x in ps[i * pen:(i + 1) * pen])]
        res.append(_sonuc("merak_dongusu", not eksik, f"tepesiz pencere: {eksik or 'yok'}", f">=1 tepe (>= {H['tepe_esigi_kat']}x ort) / {pen} sn"))
        pk = ps.index(max(ps)) / max(len(ps), 1)
        lo, hi = H["doruk_konum_oran"]
        res.append(_sonuc("doruk", lo <= pk <= hi, f"doruk %{pk * 100:.0f}", f"%{lo * 100:.0f}-%{hi * 100:.0f}"))

    c = cuts(path)
    ham["kesimler"] = [round(x, 2) for x in c]
    n_cekim = len(c) + 1
    ort_cekim = dur / n_cekim
    bounds = [0.0] + c + [dur]
    max_cekim = max(b - a for a, b in zip(bounds, bounds[1:]))
    ok = R["ort_cekim_min_s"] <= ort_cekim <= R["ort_cekim_max_s"] and max_cekim <= R["surekli_kamera_cekim_max_s"]
    res.append(_sonuc("cekim_suresi", ok, f"ort çekim {ort_cekim:.2f} sn ({len(c)} kesim), en uzun {max_cekim:.1f} sn",
                      f"ort {R['ort_cekim_min_s']}-{R['ort_cekim_max_s']} sn, en uzun <= {R['surekli_kamera_cekim_max_s']}"))
    res.append(_sonuc("sahne_cesitliligi", max_cekim <= R["sahne_degisim_aralik_s"][1] + 0.5, f"en uzun aynı çekim {max_cekim:.1f} sn", f"<= {R['sahne_degisim_aralik_s'][1]} sn"))

    if pr["has_audio"]:
        ld = loudness(path)
        ham["ses"] = ld
        li, tp, lra = ld["lufs"], ld["true_peak"], ld["lra"]
        ok = li is not None and abs(li - Se["lufs_hedef"]) <= Se["tolerans"] and (tp is None or tp <= Se["true_peak_max_dbtp"]) and (lra is None or lra <= Se["lra_max"])
        res.append(_sonuc("lufs", ok, f"{li} LUFS, TP {tp} dBTP, LRA {lra} LU", f"{Se['lufs_hedef']}±{Se['tolerans']} LUFS, TP <= {Se['true_peak_max_dbtp']}, LRA <= {Se['lra_max']}"))
        sl = silences(path)
        tot, mx = sum(sl), max(sl, default=0.0)
        res.append(_sonuc("sessizlik", tot <= Se["sessizlik_toplam_max_s"] and mx <= Se["sessizlik_tek_max_s"], f"toplam {tot:.2f} sn, en uzun {mx:.2f} sn ({len(sl)} adet)",
                          f"toplam <= {Se['sessizlik_toplam_max_s']} sn, tek <= {Se['sessizlik_tek_max_s']} sn"))
        rc = rms_curve(path)
        ham["rms_ornek"] = len(rc)
        if rc:
            start = next((i * Se["rms_pencere_s"] for i, v in enumerate(rc) if v > -45), None)
            ilk_rms = 10 * math.log10(max(sum(10 ** (0.1 * v) for v in rc[:10]) / len(rc[:10]), 1e-12))
            res.append(_sonuc("ilk_ses", start is not None and start <= K["ses_baslangic_max_s"] and ilk_rms >= K["rms_ilk_s_min_db"],
                              f"ses başlangıcı {start}, ilk sn RMS {ilk_rms:.1f} dB", f"<= {K['ses_baslangic_max_s']} sn, RMS >= {K['rms_ilk_s_min_db']} dB"))
            on = sum(1 for a, b in zip(rc, rc[1:]) if b - a >= Se["onset_sicrama_db"] and b > -50)
            opers = on / max(dur, 1e-6)
            res.append(_sonuc("ses_vurus", opers >= Se["onset_per_sn_min"], f"{opers:.2f} olay/sn", f">= {Se['onset_per_sn_min']}/sn"))
            son = rc[-int(B["son_rms_pencere_s"] / Se["rms_pencere_s"]):]
            son_rms = 10 * math.log10(max(sum(10 ** (0.1 * v) for v in son) / len(son), 1e-12))
        else:
            son_rms = -120.0
    else:
        res.append(_sonuc("lufs", False, "ses yok", "ses akışı gerekli"))
        son_rms = -120.0
    mae = first_last_mae(path, dur) if np is not None else None
    ham["ilk_son_mae"] = mae
    mod_b = mae is not None and mae <= B["mod_b_ilk_son_kare_mae_max"]
    mod_a = son_rms >= B["son_rms_min_db"]
    res.append(_sonuc("loop", mod_a or mod_b, f"mod {'loop' if mod_b else 'punchline'}; son 0.3 sn RMS {son_rms:.1f} dB, ilk/son MAE {mae if mae is None else round(mae, 1)}",
                      f"son RMS >= {B['son_rms_min_db']} dB (kesik bitiş) veya MAE <= {B['mod_b_ilk_son_kare_mae_max']}"))

    if spec is not None:
        for b in S.kontrol_spec(spec):
            res.append(dict(id=b["id"], seviye=b["seviye"], durum="basarisiz" if b["durum"] == "basarisiz" else "uyari", deger="spec", esik="-", mesaj=b["mesaj"]))
    if spec is not None and S.sinema(spec):
        for r in res:   # 8 Ara: gerçek ve sakin çekim (yükselen Ay) "hareketsiz" sayılıp belgeseli düşürüyordu; bu kurallar yapay görseller içindi
            if r["id"] in HAREKET_KURALLARI and r["durum"] == "basarisiz":
                r["durum"], r["mesaj"] = "uyari", (r.get("mesaj") or "") + " (sinema modu: gerçek çekim, yalnız uyarı)"
    gecti = not any(r["durum"] == "basarisiz" for r in res)
    return dict(dosya=path, surum=S.SURUM, gecti=gecti, sonuclar=res, ham=ham)


def yazdir(rapor):
    ikon = {"gecti": "OK  ", "uyari": "UYARI", "basarisiz": "FAIL"}
    for r in rapor["sonuclar"]:
        print(f"[{ikon[r['durum']]:5}] {r['id']:<22} ({r['seviye']:<6}) {r['deger']}  | eşik: {r['esik']} {r['mesaj']}")
    bas = sum(r["durum"] == "basarisiz" for r in rapor["sonuclar"])
    uy = sum(r["durum"] == "uyari" for r in rapor["sonuclar"])
    print(f"SONUÇ: {'GEÇTİ' if rapor['gecti'] else 'BAŞARISIZ'} ({bas} zorunlu başarısız, {uy} uyarı)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("--spec", help="isteğe bağlı: sahne spec JSON (altyazı/kanca denetimi)")
    ap.add_argument("--json", help="raporu JSON olarak yaz")
    a = ap.parse_args(argv)
    try:
        spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else None
        rapor = olc(a.video, spec)
    except Exception as e:
        print("ölçüm hatası:", type(e).__name__, str(e)[:200], file=sys.stderr)
        return 2
    yazdir(rapor)
    if a.json:
        json.dump(rapor, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0 if rapor["gecti"] else 1


if __name__ == "__main__":
    sys.exit(main())
