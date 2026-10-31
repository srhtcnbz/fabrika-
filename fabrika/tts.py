"""İsteğe bağlı seslendirme (edge-tts, ücretsiz, anahtar gerekmez). Kurulu değilse veya herhangi bir hata olursa
None döner ve video sessiz üretilir: seslendirme hiçbir zaman üretimi durdurmaz."""
import asyncio, os, re, subprocess, tempfile
import imageio_ffmpeg

VOICE = os.environ.get("FABRIKA_VOICE", "tr-TR-AhmetNeural")
_VOICE = [VOICE]
PAD = 0.5          # sahne, konuşmadan en az bu kadar uzun sürsün


def _ffmpeg(*args):
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", *args], check=True)


def _duration(path):
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        raise RuntimeError("ses süresi okunamadı")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


async def _speak(edge_tts, text, path):
    await edge_tts.Communicate(text, _VOICE[0]).save(path)


def synth(spec, voice=None):
    """spec['scenes'][i]['say'] metinlerini seslendirir, sahne sürelerini konuşmaya göre uzatır (yerinde)
    ve birleşik ses dosyasının yolunu döndürür. Olmazsa None (spec'e dokunulmaz)."""
    _VOICE[0] = voice or VOICE
    try:
        import edge_tts
    except Exception:
        print("seslendirme: edge-tts kurulu değil, video sessiz üretilecek")
        return None
    try:
        d = tempfile.mkdtemp()
        parts, new_durs = [], []
        for i, sc in enumerate(spec["scenes"]):
            dur = sc["dur"]
            f = None
            if sc.get("say"):
                f = f"{d}/s{i}.mp3"
                for attempt in range(3):
                    try:
                        asyncio.run(_speak(edge_tts, sc["say"], f))
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                dur = max(dur, _duration(f) + PAD)
            new_durs.append(dur)
            wav = f"{d}/p{i}.wav"
            if f:
                _ffmpeg("-i", f, "-af", f"apad=whole_dur={dur:.3f}", "-t", f"{dur:.3f}", "-ar", "44100", "-ac", "1", wav)
            else:
                _ffmpeg("-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.3f}", wav)
            parts.append(wav)
        lst = f"{d}/list.txt"
        open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
        out = f"{d}/voice.m4a"
        _ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c:a", "aac", "-b:a", "96k", out)
        for sc, nd in zip(spec["scenes"], new_durs):      # her şey başarılıysa süreleri uygula
            sc["dur"] = round(nd, 3)
        return out
    except Exception as e:
        print(f"seslendirme başarısız ({type(e).__name__}), video sessiz üretilecek")
        return None
