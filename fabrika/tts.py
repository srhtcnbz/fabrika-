"""Seslendirme (edge-tts, ücretsiz, anahtar gerekmez). Kurulu değilse veya hata olursa None döner, video sessiz üretilir:
seslendirme hiçbir zaman üretimi durdurmaz.

Doğallık için tüm anlatım TEK parça seslendirilir (cümleler arası tonlama kopmaz), sonra kelime zaman damgalarıyla
sahne sınırlarından kesilir. Sahne görüntüsü konuşmadan uzunsa yalnızca o sahnenin sonuna sessizlik eklenir."""
import asyncio, os, re, subprocess, tempfile, time
from .tts_models import model_chain, is_transient, retry_rounds
from .tts_clean import normalize
from . import belgesel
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
    t = normalize(text)                                  # km/h, °F, 1.000.000, $, m/s² ... (FABRIKA_TTS_CLEAN=0 kapatır)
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
    rate = (os.getenv("FABRIKA_VOICE_RATE") or "-3%") if MOOD[0] == "anlati" else RATE
    try:
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=PITCH, boundary="WordBoundary")
    except TypeError:                                   # eski edge-tts: boundary parametresi yok, kelime sınırı varsayılan
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=PITCH)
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


GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELS = model_chain(os.environ.get("FABRIKA_TTS_MODEL", ""))          # ana model 3.8; hata/kota olursa sıradakine geçer
LAST_VOICE = [None]
GEMINI_VOICES = ["Charon", "Puck", "Fenrir", "Orus", "Kore"]


def _rotating_voice():
    """FABRIKA_GEMINI_VOICE verilmişse hep o; yoksa her gün sıradaki ses (videolar aynı sesle bıktırmasın)."""
    import datetime as dt
    return os.environ.get("FABRIKA_GEMINI_VOICE") or GEMINI_VOICES[dt.date.today().toordinal() % len(GEMINI_VOICES)]
STYLE = ("Aşağıdaki metni Türkçe olarak, merak uyandıran, enerjik ama doğal bir belgesel anlatıcısı gibi oku. "
         "Akıcı ve canlı bir tempo kullan, soruları gerçekten soruyormuş gibi, şaşırtıcı kısımları vurgulayarak söyle. "
         "Yalnızca metni oku, bu talimatı okuma.")


LANG = ["tr"]     # seslendirilen videonun dili (synth doldurur); İngilizce kanal: PromptLab Facts (13 Ara)
STYLE_EN = ("Read the following text in natural American English, like a curious, energetic documentary narrator. Keep a lively, "
            "flowing pace, ask questions as real questions and stress the surprising parts. Read only the text, not this instruction.")
STYLE_EN_38 = "Natural American English; curious, energetic documentary narrator; lively pace, real questions, surprising parts stressed."
STYLE_DOC_EN = ("Read the following text in natural American English as a cinematic documentary narrator: calm, deep, warm and assured; "
                "unhurried, with a short breath between sentences and gentle stress on key words. Read only the text, not this instruction.")
STYLE_DOC_EN_38 = "Natural American English cinematic documentary narrator: calm, deep, warm and assured; unhurried, short breaths between sentences."


def _body(model, text, voice):
    """İstek gövdesi: 3.8+ modellerde stil ayrı alanda (speech_metadata) ve ses adı voiceConfig.voice; eskilerde talimat metnin başında."""
    modern = model.startswith(("gemini-3.8", "gemini-4"))
    style = STYLE_38 if modern else STYLE
    if MOOD[0] == "belgesel":
        style = STYLE_DOC_38 if modern else STYLE_DOC
    elif MOOD[0] == "anlati":
        style = belgesel.DELIVERY + ("" if modern else " Yalnızca aşağıdaki metni oku.")
    if LANG[0] == "en":
        style = ((STYLE_DOC_EN_38 if modern else STYLE_DOC_EN) if MOOD[0] in ("belgesel", "anlati")
                 else (STYLE_EN_38 if modern else STYLE_EN))
    if modern:
        return {"contents": [{"role": "user", "parts": [{"text": text, "speech_metadata": {"style": style}}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": voice}}}}
    return {"contents": [{"role": "user", "parts": [{"text": f"{style}\n\n{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}


MOOD = [None]          # "belgesel": sakin, derin anlatıcı (spec["voice_style"]); synth her videoda ayarlar
STYLE_DOC = ("Aşağıdaki metni Türkçe olarak, sinema belgeseli anlatıcısı gibi oku: sakin, derin, ağırbaşlı ve sıcak bir ses; "
             "acele etme, cümle aralarında kısa nefes payı bırak, önemli kelimeleri hafifçe vurgula. Yalnızca metni oku, bu talimatı okuma.")
STYLE_DOC_38 = "Türkçe sinema belgeseli anlatıcısı: sakin, derin, ağırbaşlı ve sıcak; acele etmeden, cümle aralarında kısa nefes payı."
STYLE_38 = "Türkçe, merak uyandıran, enerjik ama doğal bir belgesel anlatıcısı; akıcı ve canlı tempo, sorular gerçek soru gibi, şaşırtıcı yerler vurgulu."


def _gemini(text, path, voice=None, models=None):
    """Gemini TTS: tek parça doğal anlatım -> wav. Başarısızsa istisna. Kullanılan modeli LAST_MODEL'e yazar."""
    import base64, requests, wave
    voice, last = voice or _rotating_voice(), None
    rounds = 1 + retry_rounds(os.environ.get("FABRIKA_TTS_RETRY", "1"))
    for rnd in range(rounds):
        transient = False
        for model in (models or GEMINI_MODELS):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": GEMINI_KEY}, json=_body(model, text, voice), timeout=180)
                if r.status_code != 200:
                    last = f"{model}: HTTP {r.status_code} {r.text[:200]}"
                    print("Gemini TTS:", last)
                    transient = transient or is_transient(r.status_code)
                    continue
                part = next(p for p in r.json()["candidates"][0]["content"]["parts"] if "inlineData" in p)
                data = base64.b64decode(part["inlineData"]["data"])
                if data[:4] == b"RIFF":
                    open(path, "wb").write(data)
                else:                                            # başlıksız 16 bit PCM, 24 kHz mono
                    with wave.open(path, "wb") as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
                print(f"seslendirme: Gemini {model} / {voice}")
                LAST_VOICE[0] = voice
                LAST_MODEL[0] = model
                return
            except Exception as e:
                last = f"{model}: {type(e).__name__} {str(e)[:120]}"
        if not transient or rnd == rounds - 1:
            break
        print("Gemini TTS: kota/sunucu hatası, 20 sn sonra tüm modeller bir kez daha denenecek")
        time.sleep(20)
    raise RuntimeError(f"Gemini TTS olmadı ({last})")


LAST_MODEL = [None]


def _silences(path):
    """[(başlangıç, bitiş)] sessiz aralıklar (cümle araları)."""
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", path, "-af", "silencedetect=noise=-38dB:d=0.16", "-f", "null", "-"],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(st, en))


def _cuts_from_silence(texts, path, total):
    """Sahne sınırlarını, metin uzunluğuna göre beklenen zamana en yakın cümle arası sessizlikten seç."""
    live = [i for i, t in enumerate(texts) if t]
    lens = [len(texts[i]) for i in live]
    sil = [(a, b) for a, b in _silences(path) if 0.2 < a and b < total - 0.1]
    cuts, used, acc, prev = {}, set(), 0, 0.0
    for n, i in enumerate(live[:-1]):
        acc += lens[n]
        want = total * acc / sum(lens)
        cand = [(abs((a + b) / 2 - want) - (b - a), k) for k, (a, b) in enumerate(sil) if k not in used and (a + b) / 2 > prev]
        if not cand:
            t = proportional_cut(want, prev, total)
            if t is None:
                raise RuntimeError("cümle araları bulunamadı")
            print("Gemini seslendirme: cümle arası sessizlik yok, kesim metin oranına göre")
            cuts[i] = prev = t
            continue
        _, k = min(cand)
        used.add(k)
        cuts[i] = prev = (sil[k][0] + sil[k][1]) / 2
    return cuts


def _cuts_from_words(texts, wt, sil):
    """25 Ara: sahne sınırı, duyulan son kelime ile sonraki sahnenin ilk kelimesi arasındaki sessizliğin ortası. Metin oranından tahmin,
    cümle içindeki bir nefesi sınır sanıp "su | sızıyor" diye böldü; son kelime ve altyazısı sonraki sahneye kaydı. Tutarsızsa None."""
    live = [i for i, t in enumerate(texts) if t]
    if not wt or len(wt) != sum(len(texts[i].split()) for i in live):
        return None
    cuts, k, prev = {}, 0, 0.0
    for i in live[:-1]:
        k += len(texts[i].split())
        son, ilk = wt[k - 1][1], wt[k][0]
        # yanlış duyulan kelimenin zamanı aradeğerdir: iki komşu kelimeyi de kapsayan pencerede EN UZUN sessizlik cümle arasıdır
        sol, sag = wt[max(0, k - 2)][1], wt[min(len(wt) - 1, k + 1)][0]
        ara = [(y - x, (x + y) / 2) for x, y in sil if x >= sol - .1 and y <= sag + .1]
        t = max(ara)[1] if ara else (son + ilk) / 2
        if t < prev + .4:
            return None
        cuts[i] = prev = t
    return cuts


def cut_fallback_enabled(env=None):
    v = (os.environ.get("FABRIKA_TTS_CUT_FALLBACK", "") if env is None else env or "").strip().lower()
    return v not in ("0", "off", "false", "hayir", "eski")


def proportional_cut(want, prev, total, min_gap=0.4, tail=0.4):
    """Sessizlik bulunamayınca kesimi metin oranından gelen `want` anına koy (ses kesilmez, yalnız görsel geçer).
    Gözlem (Actions 4 Ara 10:30): 'cümle araları bulunamadı' -> Gemini sesi atılıp edge-tts'e düşüldü.
    Önceki kesimden `min_gap`, sondan `tail` sn içeri sıkıştırılır; sığmıyorsa None (eski davranış: hata)."""
    if not cut_fallback_enabled():
        return None
    t = max(want, prev + min_gap)
    if t > total - tail:
        return None
    return t


def _norm(w):
    return re.sub(r"[^\w]", "", w.replace("I", "ı").replace("İ", "i").lower())


def _whisper_words(path):
    """Ücretsiz konuşma tanıma (faster-whisper) ile kelime zamanları; kurulu değilse None."""
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return None
    try:
        m = WhisperModel(os.environ.get("FABRIKA_ASR_MODEL", "base"), device="cpu", compute_type="int8")
        import numpy as np                     # sesi ffmpeg ile çöz: faster-whisper'ın PyAV yolu yeni PyAV ile bozuk (metadata_errors)
        raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True, check=True).stdout
        segs, _ = m.transcribe(np.frombuffer(raw, np.float32).copy(), language=LANG[0], word_timestamps=True, vad_filter=False, beam_size=1)
        return [(w.start, w.end, w.word.strip()) for sg in segs for w in (sg.words or []) if w.word.strip()]
    except Exception as e:
        import traceback
        print(f"altyazı: konuşma tanıma olmadı ({type(e).__name__}: {str(e)[:300]})")
        print("".join(traceback.format_exc().splitlines(True)[-6:]))
        return None


def _align(script_words, heard):
    """Metindeki kelimelere (doğru yazım) duyulan kelimelerin zamanlarını eşle; eşleşmeyenleri komşulardan aradeğerle."""
    from difflib import SequenceMatcher
    a, b = [_norm(w) for w in script_words], [_norm(w[2]) for w in heard]
    t = [None] * len(script_words)
    for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = (heard[blk.b + k][0], heard[blk.b + k][1])
    known = [k for k, x in enumerate(t) if x]
    if len(known) < max(2, len(t) // 3):
        return None
    for k in range(len(t)):
        if t[k]:
            continue
        lo = max([j for j in known if j < k], default=None)
        hi = min([j for j in known if j > k], default=None)
        s0 = t[lo][1] if lo is not None else (t[hi][0] - .3 * (hi - k))
        s1 = t[hi][0] if hi is not None else (t[lo][1] + .3 * (k - lo))
        n0 = (lo if lo is not None else k - 1)
        n1 = (hi if hi is not None else k + 1)
        f0, f1 = (k - n0 - 1) / max(1, n1 - n0 - 1), (k - n0) / max(1, n1 - n0 - 1)
        t[k] = (s0 + (s1 - s0) * f0, s0 + (s1 - s0) * f1)
    return [(x[0], x[1], w) for x, w in zip(t, script_words)]


def _proportional(script_words, total):
    """Konuşma tanıma yoksa: kelimeleri harf sayısına göre konuşma süresine yay (sessizlikleri kırp)."""
    sil = _SIL[0]
    s0 = next((b for a, b in sil if a < .05), 0.0)
    s1 = next((a for a, b in reversed(sil) if b > total - .05), total)
    L = [len(w) + 1 for w in script_words]
    T, acc, out = sum(L), 0, []
    for w, l in zip(script_words, L):
        a = s0 + (s1 - s0) * acc / T
        acc += l
        out.append((a, s0 + (s1 - s0) * acc / T, w))
    return out


_SIL = [[]]


NEFES = {"hook": 0.6}      # sinema: konuşma bittikten sonra sahnede kalan sessizlik (sn); hook'ta kısa, ortada bir nefes
NEFES_ORTA, SAHNE_MIN = 1.0, 2.4


def _speech_end(a, b):
    """Sahnenin [a, b] ses dilimindeki konuşmanın bittiği an: b'yi içeren sessizliğin başı, yoksa b."""
    for x, y in _SIL[0]:
        if a < x <= b <= y + .05:
            return x
    return b                                     # sessizlik ölçülemedi: konuşmayı kesme riskine girme


def _assemble(spec, texts, full, cuts, d, wt=None):
    from . import standartlar
    sinema = standartlar.sinema(spec)
    say = [len(t.split()) for t in texts]
    sirali = bool(wt) and len(wt) == sum(say)     # altyazı kelimesi metindeki sırasıyla sahnesine gider: zamanı kaysa da komşu sahnede çıkmaz
    total = _duration(full)
    live = [i for i, t in enumerate(texts) if t]
    parts, new_durs, prev = [], [], 0.0
    for i, sc in enumerate(spec["scenes"]):
        wav = f"{d}/p{i}.wav"
        if texts[i]:
            a, b = prev, cuts.get(i, total)
            need = (b - a) + (TAIL if i == live[-1] else 0)
            dur = max(sc["dur"], need + 0.15)
            if sinema and i != live[-1]:             # 24 Ara: soru 2,4 sn'de bitip ekran 4,7'ye kadar sessiz duruyordu; izleyici tam orada kaydırıyor
                dur = min(dur, max(SAHNE_MIN, _speech_end(a, b) - a + NEFES.get(sc.get("type"), NEFES_ORTA)))
            _ffmpeg("-ss", f"{a:.3f}", "-to", f"{min(b, a + dur):.3f}", "-i", full, "-af", f"apad=whole_dur={dur:.3f}", "-t", f"{dur:.3f}",
                    "-ar", "44100", "-ac", "1", wav)
            if wt:                                   # kelime altyazısı: sahne saniyesine çevrilmiş zamanlar
                k0 = sum(say[:i])
                kel = wt[k0:k0 + say[i]] if sirali else [t for t in wt if a <= (t[0] + t[1]) / 2 < b]
                son = max(.2, _speech_end(a, b) - a)
                bas = [min(max(0.0, x - a), son - .1) for x, _, _ in kel]
                sc["words"] = [[round(s, 3), round(min(max(y - a, s + .1), dur), 3), w] for s, (_, y, w) in zip(bas, kel)]
            prev = b
        else:
            dur = sc["dur"]
            _ffmpeg("-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.3f}", wav)
        new_durs.append(dur)
        parts.append(wav)
    lst = f"{d}/list.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    out = f"{d}/voice.wav"
    # ses zinciri: uğultu kes, sıcaklık (150 Hz) ve netlik (3,2 kHz), hafif kompresör, limiter
    _ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-af",
            "highpass=f=75,equalizer=f=150:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=3,"
            "acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=3dB,alimiter=limit=0.9",
            "-ar", "44100", "-ac", "1", out)
    for sc, nd in zip(spec["scenes"], new_durs):      # her şey başarılıysa süreleri uygula
        sc["dur"] = round(nd, 3)
    return out


def _edge_full(texts, full, voice, out_words=None):
    import edge_tts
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
    if out_words is not None:                       # edge kelimeleri noktalamasız; metindeki yazımla eşle
        out_words.extend(_align(" ".join(t for t in texts if t).split(), words) or words)
    live = [i for i, sp in enumerate(spans) if sp]
    return {a: (spans[a][1] + spans[b][0]) / 2 for a, b in zip(live, live[1:])}


def synth(spec, voice=None):
    """spec['scenes'][i]['say'] metinlerini seslendirir, sahne sürelerini konuşmaya göre uzatır (yerinde)
    ve birleşik ses dosyasının yolunu döndürür. Önce Gemini (GEMINI_API_KEY varsa), olmazsa edge-tts. Hiçbiri olmazsa None."""
    LAST_MODEL[0] = LAST_VOICE[0] = None
    MOOD[0] = "anlati" if belgesel.active(spec) else spec.get("voice_style")
    LANG[0] = spec.get("lang", "tr")
    texts = [clean(sc["say"]) if sc.get("say") else "" for sc in spec["scenes"]]
    if not any(texts):
        return None
    d = tempfile.mkdtemp()
    if GEMINI_KEY:
        try:
            full = f"{d}/gemini.wav"
            sep = "\n\n" if MOOD[0] == "anlati" else " "
            text = sep.join(t for t in texts if t)
            _gemini(text, full, "Charon" if MOOD[0] in ("belgesel", "anlati") else None)
            total = _duration(full)
            _SIL[0] = _silences(full)
            words = text.split()
            heard = _whisper_words(full)
            wt = (_align(words, heard) if heard else None) or _proportional(words, total)
            print(f"altyazı: {'konuşma tanıma' if heard else 'orantılı'} zamanlama, {len(wt)} kelime")
            cuts = _cuts_from_words(texts, wt, _SIL[0]) if heard else None
            return _assemble(spec, texts, full, cuts or _cuts_from_silence(texts, full, total), d, wt)
        except Exception as e:
            print(f"Gemini seslendirme olmadı ({type(e).__name__}: {str(e)[:200]}), edge-tts deneniyor")
    try:
        full, wt = f"{d}/edge.mp3", []
        LAST_MODEL[0] = None
        LAST_VOICE[0] = voice or VOICE
        print(f"seslendirme: Edge / {LAST_VOICE[0]}")
        cuts = _edge_full(texts, full, voice or VOICE, wt)
        _SIL[0] = _silences(full)                    # yarıda kalan Gemini sesinin sessizlikleri kalmasın
        return _assemble(spec, texts, full, cuts, d, wt)
    except Exception as e:
        LAST_VOICE[0] = None
        print(f"seslendirme başarısız ({type(e).__name__})")
        return None


def sample(text, voice=None):
    """Telegram'a dinletmek için tek bir örnek ses üretir. voice "gemini:Charon" biçimindeyse Gemini kullanılır."""
    MOOD[0] = None
    d = tempfile.mkdtemp()
    if voice and voice.startswith("gemini"):              # "gemini:Charon" ya da "gemini@model:Charon"
        head, name = voice.split(":", 1)
        p = f"{d}/ornek.wav"
        _gemini(clean(text), p, name, [head.split("@", 1)[1]] if "@" in head else None)
        m = f"{d}/ornek.mp3"
        _ffmpeg("-i", p, "-b:a", "128k", m)
        return m
    import edge_tts
    p = f"{d}/ornek.mp3"
    asyncio.run(_speak_timed(edge_tts, clean(text), p, voice or VOICE))
    return p
