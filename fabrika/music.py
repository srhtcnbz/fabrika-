"""Telifsiz, kodla üretilen arka plan müziği + sahne geçiş sesleri (whoosh), seslendirmenin altında otomatik kısılır.
Her video için konuya göre farklı ton/akor sırası seçilir (tohum = başlık). Hata olursa None döner, video sessiz müziksiz devam eder."""
import hashlib, os, json, re, subprocess, tempfile, wave
import numpy as np
import imageio_ffmpeg
from . import standartlar

SR = 44100
# akor dizileri (yarım ton, A=0'a göre): sakin-merak uyandıran, teknik belgesel havası
PROGS = [[0, -4, 3, -2], [0, 3, -2, 5], [0, -2, -4, -5], [0, 5, 3, -2]]


def _note(semi, octave=0):
    return 110.0 * 2 ** ((semi + 12 * octave) / 12)


def _pad(t, freqs, env):
    out = np.zeros_like(t)
    for k, f in enumerate(freqs):
        det = 1 + (k - 1.5) * 0.0015                                      # hafif detune: daha dolgun pad
        out += np.sin(2 * np.pi * f * det * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t + k) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return out * env / len(freqs)


def _lowpass(x, a):
    L = max(3, int(2 / a) | 1)                       # a küçüldükçe daha yumuşak (kutu+Hann çekirdeği)
    k = np.hanning(L)
    return np.convolve(x, k / k.sum(), mode="same")


# ---- sinema/belgesel müziği (10 Ara, Serhat: "beni o eski anlatılan zamana götürmesi lazım"): elektronik pad/kick yerine
# konunun coğrafyası ve çağına göre makam/dizi, telli çalgı (mızrap), ney benzeri üflemeli, dem (sürekli bas) ve def. Geçişte ses YOK.
DIZILER = {                       # yarım ton aralıkları
    "dogu":  [0, 1, 4, 5, 7, 8, 10],      # Hicaz: Türk, Tatar, Orta Asya, Orta Doğu, Osmanlı
    "antik": [0, 2, 3, 5, 7, 9, 10],      # Dorian: Antik Yunan, Roma, Mısır, Mezopotamya
    "bati":  [0, 2, 3, 5, 7, 8, 10],      # Aeolian: Orta Çağ Avrupa, kaleler, şövalyeler
    "doga":  [0, 3, 5, 7, 10],            # minör pentatonik: doğa, hayvanlar, okyanus, uzay
    "modern": [0, 3, 5, 7, 10],           # bilim, teknoloji, günümüz
}
CALGI = {   # (melodi çalgısı, def var mı)
    "dogu": ("mizrap", True), "antik": ("nefes", True), "bati": ("mizrap", False), "doga": ("nefes", False), "modern": ("mizrap", False)}


def _mizrap(f, dur, bright=1.0):
    """Telli çalgı (ud/saz/lavta benzeri): harmonikler, üst harmonikler daha hızlı söner, hafif inharmonisite + mızrap vuruşu."""
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for k in range(1, 11):
        fk = f * k * (1 + 0.0004 * k * k)
        if fk > SR / 2.2:
            break
        out += (bright / k ** 0.9) * np.sin(2 * np.pi * fk * t + k) * np.exp(-t * (1.6 + 0.9 * k))
    att = np.minimum(1, t / 0.003)
    click = np.random.default_rng(int(f)).standard_normal(len(t)) * np.exp(-t * 180) * 0.15
    return (out * att + click) * 0.5


def _nefes(f, dur):
    """Üflemeli (ney/kaval benzeri): yumuşak giriş, gecikmeli vibrato, nefes sesi."""
    t = np.arange(int(dur * SR)) / SR
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, np.maximum(0, t - 0.3) / 0.4)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    env = np.minimum(1, t / 0.18) * np.minimum(1, np.maximum(0, dur - t) / 0.35)
    breath = _lowpass(np.random.default_rng(int(f) + 1).standard_normal(len(t)), 0.35) * 0.25
    return (np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph) + breath) * env * 0.45


def _dem(f, n, swell=2.5):
    """Sürekli bas (dem): kök + beşli, yavaş nefes alan, koyu tını."""
    t = np.arange(n) / SR
    out = np.zeros(n)
    for base, g in ((f, 1.0), (f * 1.5, 0.45)):
        for k in range(1, 7):
            out += g / k * np.sin(2 * np.pi * base * k * t + k)
    out = _lowpass(out, 0.05) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.11 * t))
    return out * np.minimum(1, t / swell) * 0.35


def _def(kind):
    """Def/bendir: 'düm' (alçak, yuvarlak) ya da 'tek' (kenar, kuru)."""
    L = int(0.5 * SR)
    t = np.arange(L) / SR
    rng = np.random.default_rng(7 if kind == "dum" else 9)
    if kind == "dum":
        return (np.sin(2 * np.pi * (62 + 40 * np.exp(-t * 25)) * t) * np.exp(-t * 7) + 0.2 * _lowpass(rng.standard_normal(L), 0.2) * np.exp(-t * 30)) * 0.7
    return (rng.standard_normal(L) - _lowpass(rng.standard_normal(L), 0.05)) * np.exp(-t * 45) * 0.25


def _reverb(x, sec=1.4, wet=0.3):
    """Taş salon yankısı: üstel sönen gürültü çekirdeğiyle FFT evrişim."""
    L = int(sec * SR)
    ir = np.random.default_rng(3).standard_normal(L) * np.exp(-np.arange(L) / SR * 4.5 / sec)
    ir = _lowpass(ir, 0.25); ir /= np.abs(ir).sum() / 6
    m = 1 << int(np.ceil(np.log2(len(x) + L)))
    y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]
    return (1 - wet) * x + wet * y


ASSETS_MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "music")


def _use_real_music():
    return os.environ.get("FABRIKA_REAL_MUSIC", "1").strip().lower() not in ("0", "false", "no", "off")


def _use_ambient():
    return os.environ.get("FABRIKA_AMBIENT", "1").strip().lower() not in ("0", "false", "no", "off")


def _music_asset(mood):
    for ext in (".ogg", ".mp3", ".wav"):
        p = os.path.join(ASSETS_MUSIC, f"{mood}{ext}")
        if os.path.isfile(p):
            return p
    return None


def _ambient_bed(mood, n, seed=0):
    """Belgesel arka planına çok hafif organik ortam yatağı (rüzgâr/salon havası); sesi asla bastırmaz."""
    rng = np.random.default_rng(seed % 2**32)
    noise = rng.standard_normal(n)
    cutoff = {"doga": 0.04, "dogu": 0.025, "antik": 0.025, "bati": 0.03, "modern": 0.02}.get(mood, 0.03)
    bed = _lowpass(noise, cutoff)
    t = np.arange(n) / SR
    swell = 0.75 + 0.25 * np.sin(2 * np.pi * 0.08 * t)
    bed = bed * swell
    return bed / (np.max(np.abs(bed)) + 1e-9) * 0.05


def _load_real_cinema(path, n, seed=0, mood="doga"):
    """CC0 gerçek enstrümanlı kaydı çözer, gerekirse çapraz geçişle süreye uzatır ve hafif ortam yatağı ekler."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    r = subprocess.run([ff, "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "pipe:1"],
                       capture_output=True, check=True)
    src = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64) / 32767.0
    if len(src) < SR:
        raise ValueError("müzik dosyası çok kısa")
    # Aynı ruh halindeki farklı videolarda başlangıç noktası hafifçe değişsin (0, 6 veya 12 sn)
    off = ((seed % 3) * 6) * SR
    if len(src) > off + int(0.6 * len(src)) and off > 0:
        src = np.concatenate([src[off:], src[:off]])
    if len(src) >= n:
        mix = src[:n].copy()
    else:
        xf = min(int(2.0 * SR), len(src) // 4)
        step = len(src) - xf
        mix = np.zeros(n, dtype=np.float64)
        pos = 0
        first = True
        while pos < n:
            take = min(len(src), n - pos)
            seg = src[:take].copy()
            if not first and xf > 0:
                ov = min(xf, take)
                w = np.linspace(0, np.pi / 2, ov)
                mix[pos:pos + ov] *= np.cos(w)
                seg[:ov] *= np.sin(w)
            mix[pos:pos + take] += seg
            pos += step
            first = False
    if _use_ambient():
        mix = mix + _ambient_bed(mood, n, seed + 17)
    ramp = min(int(0.03 * SR), n // 4)
    mix[:ramp] *= np.linspace(0, 1, ramp)
    mix[-ramp:] *= np.linspace(1, 0, ramp)
    return mix / (np.max(np.abs(mix)) + 1e-9) * 0.6


def make_cinema(spec, title=""):
    """Belgesel müziği: önce assets/music/<muzik>.ogg gerçek enstrümanlı CC0 kaydı (geri alma: FABRIKA_REAL_MUSIC=0),
    yoksa spec["muzik"] (dogu/antik/bati/doga/modern) dizisinde sentez ezgi + dem + def. Geçiş sesi yok."""
    durs = [float(s["dur"]) for s in spec["scenes"]]
    total = sum(durs) + 0.5
    mood = spec.get("muzik") if spec.get("muzik") in DIZILER else "doga"
    h = int(hashlib.md5(title.encode()).hexdigest(), 16)
    n = int(total * SR)
    asset = _music_asset(mood) if _use_real_music() else None
    if asset:
        try:
            return _load_real_cinema(asset, n, seed=h, mood=mood)
        except Exception as e:
            print(f"gerçek belgesel müziği okunamadı ({type(e).__name__}: {e}), senteze dönülüyor")
    scale, (calgi, defli) = DIZILER[mood], CALGI[mood]
    rng = np.random.default_rng(h % 2**32)
    root = (h >> 4) % 5 - 2                                   # A etrafında
    bpm = 62 + (h >> 8) % 10
    beat = 60 / bpm
    mix = _dem(_note(root, -2), n)
    deg = lambda d: root + scale[d % len(scale)] + 12 * (d // len(scale))
    # ezgi: 4-6 notalık cümleler, aralarında nefes; adımlı yürüyüş, cümle sonu durak (kök/beşli)
    t, d = 1.2, len(scale)
    while t < total - 1.0:
        notes = rng.integers(4, 7)
        for j in range(notes):
            ln = float(rng.choice([1, 1, 0.5, 0.5, 2])) * beat if j < notes - 1 else 2 * beat
            d = int(np.clip(d + rng.choice([-2, -1, -1, 1, 1, 2, 0]), 3, 2 * len(scale) + 2)) if j < notes - 1 else int(rng.choice([len(scale), len(scale) + 4 if len(scale) > 5 else len(scale) + 3]))
            f = _note(deg(d), 0)
            seg = _mizrap(f, min(2.5, ln + 1.2)) if calgi == "mizrap" else _nefes(f, ln * 0.95)
            a = int(t * SR); b = min(n, a + len(seg))
            if a < n:
                mix[a:b] += 0.55 * seg[:b - a] * (0.6 + 0.4 * min(1, t / (total * 0.4)))
            t += ln
            if t >= total - 1.0:
                break
        t += 2 * beat                                             # nefes
    if defli:                                                     # düm . tek tek | düm düm tek . (yavaş, geride)
        pat = [("dum", 0), ("tek", 1.5), ("tek", 2), ("dum", 4), ("dum", 5), ("tek", 6)]
        bar = 8 * beat / 2
        k = 0
        while k * bar < total:
            for kind, off in pat:
                a = int((k * bar + off * beat / 2) * SR)
                s = _def(kind); b = min(n, a + len(s))
                if a < n:
                    mix[a:b] += (0.5 if kind == "dum" else 0.35) * s[:b - a] * min(1.0, 0.4 + k * 0.15)
            k += 1
    mix = _reverb(mix)
    ramp = int(0.03 * SR)
    mix[:ramp] *= np.linspace(0, 1, ramp)
    mix[-ramp:] *= np.linspace(1, 0, ramp)
    return mix / (np.max(np.abs(mix)) + 1e-9) * 0.6


def make(spec, title=""):
    """spec sahne sürelerine göre müzik üretir; wav yolu döndürür."""
    if standartlar.sinema(spec):
        try:
            mix = make_cinema(spec, title)
            path = f"{tempfile.mkdtemp()}/music.wav"
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                w.writeframes((mix * 32767).astype(np.int16).tobytes())
            mood = spec.get("muzik") if spec.get("muzik") in DIZILER else "doga"
            kind = "gerçek çalgı" if (_use_real_music() and _music_asset(mood)) else "sentez"
            print(f"müzik: belgesel ({mood}, {kind})")
            return path
        except Exception as e:
            print(f"belgesel müziği üretilemedi ({type(e).__name__}: {e}), müziksiz devam")
            return None
    try:
        durs = [float(s["dur"]) for s in spec["scenes"]]
        total = sum(durs) + 0.5
        h = int(hashlib.md5(title.encode()).hexdigest(), 16)
        prog, root, bpm = PROGS[h % len(PROGS)], (h >> 4) % 5 - 2, (standartlar.kinetik(spec)["bpm"] - 6 if spec.get("ritim") else 84) + (h >> 8) % 12
        n = int(total * SR)
        t = np.arange(n) / SR
        mix = np.zeros(n)
        bar = 4 * 60 / bpm * 2                                           # akor başına 2 ölçü
        i = 0
        while i * bar < total:
            a, b = int(i * bar * SR), min(n, int((i + 1) * bar * SR + 0.6 * SR))
            tt = t[a:b] - t[a]
            semi = root + prog[i % len(prog)]
            tail = 1.0 if b >= n else np.minimum(1, np.maximum(0, (tt[-1] - tt)) / 0.6)     # son akor sönmez: kesik bitiş (fade-out yok)
            env = np.minimum(1, tt / 0.8) * tail
            freqs = [_note(semi, -1), _note(semi + 7, -1), _note(semi + 12, -1), _note(semi + 15 + (0 if i % 2 else 1), -1)]
            mix[a:b] += 0.55 * _pad(tt, freqs, env)
            i += 1
        # yumuşak nabız (alt bas + hafif tık) - hareket hissi
        beat = 60 / bpm
        k = 0
        while k * beat < total:
            a = int(k * beat * SR)
            L = min(n - a, int(0.35 * SR))
            if L > 0:
                tt = np.arange(L) / SR
                semi = root + prog[int(k * beat / bar) % len(prog)]
                kick = np.sin(2 * np.pi * (_note(semi, -2) + 40 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 9)
                mix[a:a + L] += (0.35 if k % 2 == 0 else 0.18) * kick
            k += 1
        # arpej (sekizlik, yumuşak) - ikinci yarıda belirginleşir
        rng = np.random.default_rng(h % 2**32)
        k = 0
        while k * beat / 2 < total:
            a = int(k * beat / 2 * SR)
            L = min(n - a, int(0.4 * SR))
            if L > 0:
                tt = np.arange(L) / SR
                semi = root + prog[int(k * beat / 2 / bar) % len(prog)] + [0, 7, 12, 15, 19][rng.integers(5)]
                mix[a:a + L] += 0.07 * min(1.0, 0.3 + k * beat / 2 / total) * np.sin(2 * np.pi * _note(semi, 1) * tt) * np.exp(-tt * 7)
            k += 1
        mix = _lowpass(mix, 0.18)
        # sahne geçişlerinde whoosh (filtrelenmiş gürültü, yükselip alçalan)
        tc = 0.0
        for d in (durs[:-1] if standartlar.kinetik(spec)["sfx_whoosh"] > 0 else []):   # 10 Ara: sinemada geçiş sesi yok
            tc += d
            a, L = int((tc - 0.45) * SR), int(0.9 * SR)
            if a < 0 or a + L > n:
                continue
            noise = rng.standard_normal(L)
            sw = np.sin(np.linspace(0, np.pi, L)) ** 2
            mix[a:a + L] += 0.22 * _lowpass(noise, 0.06) * sw * 6
        # standart: ilk 0.3 sn'de ses var, bitiş kesik (fade-out yok -> son 0.3 sn RMS >= -30 dB); yalnızca klik önleyen 30 ms rampa
        ramp = int(0.03 * SR)
        mix[:ramp] *= np.linspace(0, 1, ramp)
        mix[-ramp:] *= np.linspace(1, 0, ramp)
        mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.6
        path = f"{tempfile.mkdtemp()}/music.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mix * 32767).astype(np.int16).tobytes())
        return path
    except Exception as e:
        print(f"müzik üretilemedi ({type(e).__name__}), müziksiz devam")
        return None


def make_sfx(spec):
    """Kinetik darbe ızgarasında (standartlar.KINETIK.aralik_s, sahne başından) her vuruşta: alt bas 'boom' + tık patlaması (görüntüdeki punch-zoom/flaşla aynı an).
    Sahne başlarında daha güçlü boom + kesimden önce yükselen whoosh. Müzik gibi seslendirmenin altında KISILMAZ (mix içinde ayrı iz). wav yolu ya da None."""
    try:
        K = standartlar.kinetik(spec)
        if not K["sfx_vurus"] and not K["sfx_whoosh"]:
            return None
        durs = [float(s["dur"]) for s in spec["scenes"]]
        n = int((sum(durs) + 0.5) * SR)
        out = np.zeros(n)
        rng = np.random.default_rng(7)
        tc = 0.0
        for d in durs:
            k = 0
            while k * K["aralik_s"] < d - 0.05:
                a = int((tc + k * K["aralik_s"]) * SR)
                L = min(n - a, int(0.38 * SR))
                if L > 0:
                    tt = np.arange(L) / SR
                    big = 1.0 if k == 0 else (0.85 if k % 2 == 0 else 0.7)
                    f0 = 52 if k % 2 == 0 else 70
                    boom = np.sin(2 * np.pi * (f0 + 95 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 10)
                    hit = _lowpass(rng.standard_normal(L), 0.5) * np.exp(-tt * 55)
                    out[a:a + L] += K["sfx_vurus"] * (1.0 if k == 0 else 0.0 if K["sfx_vurus"] < 0.6 else 1.0) * big * (0.9 * boom + 0.45 * hit)
                k += 1
            if tc > 0:                                           # kesime yükselen whoosh (tepe kesim anında)
                w0, wl = int((tc - 0.4) * SR), int(0.4 * SR)
                if w0 >= 0:
                    sw = np.linspace(0, 1, wl) ** 2
                    out[w0:w0 + wl] += K["sfx_whoosh"] * 0.30 * _lowpass(rng.standard_normal(wl), 0.07) * sw * 7
            tc += d
        out = np.tanh(out * 1.6)                                 # yumuşak kırpma: tepe/RMS oranı düşer, vuruşlar kısıtlanmadan yüksek duyulur
        out = out / (np.max(np.abs(out)) + 1e-9) * 0.8
        path = f"{tempfile.mkdtemp()}/sfx.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((out * 32767).astype(np.int16).tobytes())
        return path
    except Exception as e:
        print(f"sfx üretilemedi ({type(e).__name__})")
        return None


def fix_limit():
    """Düzeltme geçişindeki tepe sınırı (lineer). Eski değer 0.6 idi: gerçek TP -3.4 dBTP ölçüldüğü için (eşik -1.0)
    kazanç sınırlayıcıda yutuluyor, ses -14.6 LUFS'ta kalıp alt sınırı (-14.5) geçemiyordu. FABRIKA_SES_FIX_LIMIT=0.6 eski yola döner."""
    try:
        v = float(os.environ.get("FABRIKA_SES_FIX_LIMIT", "0.7"))
    except ValueError:
        return 0.7
    return min(0.8, max(0.4, v))


def fix_gain_db(got, hedef, kazanc_max=8.0):
    """Hedefin 1 dB altına çıkmak için gereken kazanç (dB); ölçüm yoksa ya da fark <= 1 dB ise None."""
    if got is None or hedef - got <= 1.0:
        return None
    return min(kazanc_max, hedef - 1.0 - got)


def _loudnorm_2pass(src, out):
    """İki geçişli (doğrusal) loudnorm + tepe sınırlayıcı: tek geçiş darbeli (SFX'li) karışımda hedefin altında kalıyor / TP aşıyor."""
    import json, re
    ff, n = imageio_ffmpeg.get_ffmpeg_exe(), standartlar.SES
    tgt = f"I={n['norm_I']}:TP={n['norm_TP']}:LRA={n['norm_LRA']}"
    lim = subprocess.run([ff, "-y", "-v", "error", "-i", src, "-af", "alimiter=limit=0.6:attack=2:release=40:level=disabled", f"{src}.lim.wav"], capture_output=True)
    if lim.returncode == 0:
        src = f"{src}.lim.wav"                              # darbeler önce sınırlanır: yoksa tepe, hedef gürlüğe ulaşmayı engeller
    r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", src, "-af", f"loudnorm={tgt}:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    d = json.loads(m.group(0))
    flt = (f"loudnorm={tgt}:measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}"
           f":offset={d['target_offset']}:linear=true,alimiter=limit=0.62:level=disabled,aresample=44100")
    subprocess.run([ff, "-y", "-v", "error", "-i", src, "-af", flt, "-c:a", "aac", "-b:a", "256k", out], check=True)
    got = _lufs(out)                                        # loudnorm hedefe varamadıysa (bulutta -15.6 ölçüldü) farkı kazançla kapat
    g = fix_gain_db(got, n["lufs_hedef"])
    if g is not None:                                        # hedefin 1 dB altı: tepe payı (ilk denemede TP +1.9 dBTP çıktı)
        fix = out.replace(".m4a", ".fix.m4a")
        r = subprocess.run([ff, "-y", "-v", "error", "-i", out, "-af", f"volume={g:.2f}dB,alimiter=limit={fix_limit():.2f}:attack=2:release=60:level=disabled,aresample=44100",
                            "-c:a", "aac", "-b:a", "256k", fix], capture_output=True)
        if r.returncode == 0:
            import os
            os.replace(fix, out)
            print(f"ses seviyesi düzeltildi: {got} -> {_lufs(out)} LUFS")


def normalize(path):
    """Tek iz için standart ses seviyesi (LUFS/TP/LRA hedefi standartlar.SES). Hata olursa girdiyi döndürür."""
    if not path:
        return path
    out = f"{tempfile.mkdtemp()}/norm.m4a"
    try:
        _loudnorm_2pass(path, out)
        return out
    except Exception as e:
        print(f"ses normalizasyonu başarısız ({type(e).__name__})")
        return path


VOICE_LUFS = -16.0      # seslendirme önce bu seviyeye çekilir
BED_UNDER_DB = 18.0     # müzik yatağı sesin bu kadar altında (konuşma sırasında ayrıca kısılır)
SFX_UNDER_DB = 15.0     # efekt vuruşları sesin bu kadar altında; sesi ASLA bastırmaz
VMR_MIN_DB = 12.0       # kalite kapısı: konuşma ile arka plan arası en az bu kadar fark
LAST_MIX = {}


def _lufs(path):
    """Entegre ses yüksekliği (LUFS). Ölçülemezse None."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    try:
        v = float(json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))["input_i"])   # JSON'dan sonra satır gelebilir (bulut ffmpeg)
        return v if v > -70 else None
    except Exception:
        return None


def _gain(path, target):
    """target LUFS'e ulaşmak için gereken dB kazanç (ölçülemezse 0)."""
    v = _lufs(path)
    return 0.0 if v is None else max(-30.0, min(30.0, target - v))


def mix(music_path, voice_path, sfx_path=None):
    """Konuşma önde, müzik ve efekt arkada. Her iz önce ÖLÇÜLÜR ve hedef seviyeye çekilir:
    ses -16 LUFS (yüksek geçiren + hafif kompresör + netlik), müzik 18 dB altında ve konuşurken ~8 dB daha kısılır,
    efekt 9 dB altında; efekt sesi bastırmaz. Sonuç ses/arka plan farkı (VMR) LAST_MIX'e yazılır."""
    if not music_path:
        return voice_path
    d = tempfile.mkdtemp()
    raw, out, bed = f"{d}/mix.wav", f"{d}/mix.m4a", f"{d}/bed.wav"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    LAST_MIX.clear()
    try:
        if voice_path:
            gv, gm = _gain(voice_path, VOICE_LUFS), _gain(music_path, VOICE_LUFS - BED_UNDER_DB)
            vchain = (f"aresample=44100,volume={gv:.2f}dB,highpass=f=80,"
                      "acompressor=threshold=-22dB:ratio=4:attack=5:release=120:makeup=1,"
                      "equalizer=f=3200:t=q:w=1.2:g=3,equalizer=f=250:t=q:w=1:g=-2")
            flt = (f"[1:a]{vchain},asplit[v1][v2];[0:a]aresample=44100,volume={gm:.2f}dB[m];"
                   "[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350:makeup=1[md];")
            ins = ["-i", music_path, "-i", voice_path]
            if sfx_path:
                gs = _gain(sfx_path, VOICE_LUFS - SFX_UNDER_DB)
                ins += ["-i", sfx_path]
                flt += (f"[2:a]aresample=44100,volume={gs:.2f}dB[s];[md][s]amix=inputs=2:duration=longest:normalize=0,asplit[b1][b2];"
                        "[b1][v2]amix=inputs=2:duration=longest:normalize=0[a]")
            else:
                flt += "[md]asplit[b1][b2];[b1][v2]amix=inputs=2:duration=longest:normalize=0[a]"
            subprocess.run([ff, "-y", "-v", "error", *ins, "-filter_complex", flt, "-map", "[a]", "-ar", "44100", raw,
                            "-map", "[b2]", "-ar", "44100", bed], check=True)
            lv, lb = _lufs(voice_path), _lufs(bed)
            if lv is None or lb is None:
                print(f"UYARI: ses seviyesi ölçülemedi (konuşma {lv}, arka plan {lb}); kazançlar uygulanmamış olabilir")
            if lv is not None and lb is not None:          # ses hedefe çekildiği için konuşma seviyesi = VOICE_LUFS
                LAST_MIX.update(vmr_db=round(VOICE_LUFS - lb, 1), voice_in=lv, bed=lb)
                print(f"ses karışımı: konuşma {VOICE_LUFS} LUFS, arka plan {lb} LUFS -> fark {LAST_MIX['vmr_db']} dB")
        else:
            subprocess.run([ff, "-y", "-v", "error", "-i", music_path, "-af", "volume=0.8", "-ar", "44100", raw], check=True)
        _loudnorm_2pass(raw, out)
        return out
    except Exception as e:
        print(f"ses karıştırma başarısız ({type(e).__name__}), yalnızca seslendirme")
        return voice_path