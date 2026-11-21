"""Seslendirme (edge-tts, ücretsiz, anahtar gerekmez). Kurulu değilse veya hata olursa None döner, video sessiz üretilir:
seslendirme hiçbir zaman üretimi durdurmaz.

Doğallık için tüm anlatım TEK parça seslendirilir (cümleler arası tonlama kopmaz), sonra kelime zaman damgalarıyla
sahne sınırlarından kesilir. Sahne görüntüsü konuşmadan uzunsa yalnızca o sahnenin sonuna sessizlik eklenir."""
import asyncio, os, re, subprocess, tempfile
import imageio_ffmpeg

VOICE = os.environ.get("FABRIKA_VOICE", "tr-TR-AhmetNeural")
RATE = os.environ.get("FABRIKA_VOICE_RATE", "+8%")      # kısa videoda biraz daha canlı tempo
PITCH = os.environ.get("FABRIKA_VOICE_PITCH", "+0Hz")
TAIL = 0.35        # sahnedeki konuşmadan sonra en az bu kadar nefes payı

# Seslendirmede yanlış okunan semboller/kısaltmalar -> okunuş
_UNITS = [(r"(\d)\s*°C", r"\1 derece"), (r"(\d)\s*°", r"\1 derece"), (r"%\s*(\d)", r"yüzde \1"), (r"(\d)\s*%", r"yüzde \1"),
          (r"(\d)\s*km/sa\b", r"\1 kilometre hızla"), (r"(\d)\s*km/s\b", r"\1 kilometre bölü saniye"), (r"(\d)\s*m/s\b", r"\1 metre bölü saniye"),
          (r"(\d)\s*km²", r"\1 kilometrekare"), (r"(\d)\s*m²", r"\1 metrekare"), (r"(\d)\s*m³", r"\1 metreküp"),
          (r"(\d)\s*km\b", r"\1 kilometre"), (r"(\d)\s*cm\b", r"\1 santimetre"), (r"(\d)\s*mm\b", r"\1 milimetre"), (r"(\d)\s*m\b", r"\1 metre"),
          (r"(\d)\s*kg\b", r"\1 kilogram"), (r"(\d)\s*ton\b", r"\1 ton"), (r"(\d)\s*sn\b", r"\1 saniye"), (r"(\d)\s*dk\b", r"\1 dakika"),
          (r"\bM\.Ö\.", "milattan önce"), (r"\bM\.S\.", "milattan sonra"), (r"\bvb\.", "ve benzeri"), (r"\bvs\.", "ve saire"),
          (r"(\d),(\d)", r"\1 virgül \2"), (r"\s*[–—]\s*", ", "), (r"[*_#]", ""), (r"\s{2,}", " ")]


def clean(text):
    t = str(text)
    for a, b in _UNITS:
        t = re.sub(a, b, t)
    t = t.strip()
    if t and t[-1] not in ".!?…":
        t += "."
    return t


def _ffmpeg(*args):
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", *args], check=True)


def _duration(path):
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        raise RuntimeError("ses süresi okunamadı")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


async def _speak_timed(edge_tts, text, path, voice):
    """Tek parça seslendir; kelime zamanlarını [(başlangıç_sn, bitiş_sn, kelime)] olarak döndür."""
    try:
        com = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH, boundary="WordBoundary")
    except TypeError:                                   # eski edge-tts: boundary parametresi yok, kelime sınırı varsayılan
        com = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
    words = []
    with open(path, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append((s, s + ch["duration"] / 1e7, ch["text"]))
    return words


def _scene_spans(texts, words):
    """Her sahnenin konuşma aralığı: sahne metnindeki kelime sayısına göre kelime zamanlarını paylaştır."""
    counts = [len(re.findall(r"\w+", t)) for t in texts]
    spoken = [w for w in words if re.search(r"\w", w[2])]
    total, got = sum(counts), len(spoken)
    if not total or not got:
        return None
    spans, k = [], 0
    for i, c in enumerate(counts):
        if not c:
            spans.append(None)
            continue
        n = max(1, round(c * got / total)) if i < len(counts) - 1 else got - k
        seg = spoken[k:k + n] or spoken[-1:]
        spans.append((seg[0][0], seg[-1][1]))
        k = min(got - 1, k + n)
    return spans


def synth(spec, voice=None):
    """spec['scenes'][i]['say'] metinlerini seslendirir, sahne sürelerini konuşmaya göre uzatır (yerinde)
    ve birleşik ses dosyasının yolunu döndürür. Olmazsa None (spec'e dokunulmaz)."""
    voice = voice or VOICE
    try:
        import edge_tts
    except Exception:
        print("seslendirme: edge-tts kurulu değil, video sessiz üretilecek")
        return None
    try:
        d = tempfile.mkdtemp()
        texts = [clean(sc["say"]) if sc.get("say") else "" for sc in spec["scenes"]]
        full, words = f"{d}/full.mp3", None
        for attempt in range(3):
            try:
                words = asyncio.run(_speak_timed(edge_tts, " ".join(t for t in texts if t), full, voice))
                break
            except Exception:
                if attempt == 2:
                    raise
        spans = _scene_spans(texts, words)
        if not spans:
            raise RuntimeError("kelime zamanları alınamadı")
        total = _duration(full)
        # kesim noktaları: iki sahnenin konuşması arasındaki sessizliğin ortası
        starts = [s[0] if s else None for s in spans]
        ends = [s[1] if s else None for s in spans]
        live = [i for i, s in enumerate(spans) if s]
        cut = {}
        for a, b in zip(live, live[1:]):
            cut[a] = (ends[a] + starts[b]) / 2
        parts, new_durs, prev = [], [], 0.0
        for i, sc in enumerate(spec["scenes"]):
            wav = f"{d}/p{i}.wav"
            if spans[i]:
                a, b = (0.0 if i == live[0] else prev), (cut.get(i, total))
                need = (b - a) + (TAIL if i == live[-1] else 0)
                dur = max(sc["dur"], need + 0.15)
                _ffmpeg("-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", full, "-af", f"apad=whole_dur={dur:.3f}", "-t", f"{dur:.3f}",
                        "-ar", "44100", "-ac", "1", wav)
                prev = b
            else:
                dur = sc["dur"]
                _ffmpeg("-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.3f}", wav)
            new_durs.append(dur)
            parts.append(wav)
        lst = f"{d}/list.txt"
        open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
        out = f"{d}/voice.wav"
        # ses zinciri: uğultu kes, hafif sıkıştır, "presence" (3 kHz) ve sıcaklık (150 Hz) ekle, hafif yankı yok (kuru, net)
        _ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-af",
                "highpass=f=75,equalizer=f=150:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=3,"
                "acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=3dB,alimiter=limit=0.9",
                "-ar", "44100", "-ac", "1", out)
        for sc, nd in zip(spec["scenes"], new_durs):      # her şey başarılıysa süreleri uygula
            sc["dur"] = round(nd, 3)
        return out
    except Exception as e:
        print(f"seslendirme başarısız ({type(e).__name__}: {str(e)[:160]}), video sessiz üretilecek")
        return None


def sample(text, voice=None):
    """Telegram'a dinletmek için tek bir örnek ses (mp3) üretir."""
    import edge_tts
    p = f"{tempfile.mkdtemp()}/ornek.mp3"
    asyncio.run(_speak_timed(edge_tts, clean(text), p, voice or VOICE))
    return p
