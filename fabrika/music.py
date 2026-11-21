"""Telifsiz, kodla üretilen arka plan müziği + sahne geçiş sesleri (whoosh), seslendirmenin altında otomatik kısılır.
Her video için konuya göre farklı ton/akor sırası seçilir (tohum = başlık). Hata olursa None döner, video sessiz müziksiz devam eder."""
import hashlib, subprocess, tempfile, wave
import numpy as np
import imageio_ffmpeg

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


def make(spec, title=""):
    """spec sahne sürelerine göre müzik üretir; wav yolu döndürür."""
    try:
        durs = [float(s["dur"]) for s in spec["scenes"]]
        total = sum(durs) + 0.5
        h = int(hashlib.md5(title.encode()).hexdigest(), 16)
        prog, root, bpm = PROGS[h % len(PROGS)], (h >> 4) % 5 - 2, 84 + (h >> 8) % 16
        n = int(total * SR)
        t = np.arange(n) / SR
        mix = np.zeros(n)
        bar = 4 * 60 / bpm * 2                                           # akor başına 2 ölçü
        i = 0
        while i * bar < total:
            a, b = int(i * bar * SR), min(n, int((i + 1) * bar * SR + 0.6 * SR))
            tt = t[a:b] - t[a]
            semi = root + prog[i % len(prog)]
            env = np.minimum(1, tt / 0.8) * np.minimum(1, np.maximum(0, (tt[-1] - tt)) / 0.6 + 0.0)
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
        for d in durs[:-1]:
            tc += d
            a, L = int((tc - 0.45) * SR), int(0.9 * SR)
            if a < 0 or a + L > n:
                continue
            noise = rng.standard_normal(L)
            sw = np.sin(np.linspace(0, np.pi, L)) ** 2
            mix[a:a + L] += 0.22 * _lowpass(noise, 0.06) * sw * 6
        mix[: int(0.5 * SR)] *= np.linspace(0, 1, int(0.5 * SR))
        mix[-int(1.2 * SR):] *= np.linspace(1, 0, int(1.2 * SR))
        mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.6
        path = f"{tempfile.mkdtemp()}/music.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mix * 32767).astype(np.int16).tobytes())
        return path
    except Exception as e:
        print(f"müzik üretilemedi ({type(e).__name__}), müziksiz devam")
        return None


def mix(music_path, voice_path):
    """Müziği seslendirmenin altına yerleştirir (konuşurken otomatik kısılır). İkisinden biri yoksa diğerini döndürür."""
    if not music_path:
        return voice_path
    out = f"{tempfile.mkdtemp()}/mix.m4a"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    try:
        if voice_path:
            flt = ("[0:a]volume=0.32[m];[1:a]aresample=44100,asplit[v1][v2];"
                   "[m][v1]sidechaincompress=threshold=0.015:ratio=12:attack=10:release=450[md];"
                   "[md][v2]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=44100[a]")
            subprocess.run([ff, "-y", "-v", "error", "-i", music_path, "-i", voice_path, "-filter_complex", flt,
                            "-map", "[a]", "-c:a", "aac", "-b:a", "160k", out], check=True)
        else:
            subprocess.run([ff, "-y", "-v", "error", "-i", music_path, "-af", "volume=0.8", "-c:a", "aac", "-b:a", "160k", out], check=True)
        return out
    except Exception as e:
        print(f"ses karıştırma başarısız ({type(e).__name__}), yalnızca seslendirme")
        return voice_path
