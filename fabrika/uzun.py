"""Uzun video (yatay 16:9, 8-10 dk) v1: senaryo -> görseller -> bölüm bölüm seslendirme -> ffmpeg Ken Burns kurgu -> birleştirme.
Tarayıcı/3D motoru kullanmaz (hızlı, Actions 50 dk sınırına sığar). Kanala YÜKLEMEZ: tam kalite şifreli olarak release'e,
480p önizleme Telegram'a gider. Konu/tarz: channels.yaml 'uzun' {konu, tarz}; yoksa ilk fragman adayı.
Çalıştırma: Actions -> fabrika -> step=uzun."""
import json, os, re, subprocess, tempfile
import imageio_ffmpeg

W, H, FPS = 1920, 1080, 25
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Poppins-Bold.ttf")
STYLE_L = ("cinematic photorealistic documentary still, natural light, highly detailed, wide 16:9 landscape composition, "
           "film grain, the main subject clearly recognizable")
AI_MAX = int(os.environ.get("FABRIKA_UZUN_AI_MAX", "12"))     # AI görsel bütçesi (günlük ücretsiz kota Shorts ile ortak)
FF = imageio_ffmpeg.get_ffmpeg_exe()


def _ff(*args):
    subprocess.run([FF, "-y", "-v", "error", *args], check=True)


# ---------------------------------------------------------------- senaryo
def _prompt(konu, tarz, err=None):
    from . import fragman
    p = f"""Sen Türkçe bir YouTube belgesel kanalının senaristisin. Yatay, 8-10 dakikalık, yüzsüz (anlatıcı sesi + görseller) bir belgesel yaz.
KONU: {konu}
TARZ: {fragman.TARZLAR.get(tarz, tarz)}
Kurallar:
- 6 veya 7 bölüm; her bölümde 6-9 parça. Her parça 18-35 kelimelik, seslendirilecek tek bir paragraf ("say"). Toplam 1150-1400 kelime.
- İlk parça güçlü bir kanca: en çarpıcı soru/an. Her bölüm sonunda bir sonrakine merak köprüsü kur. Son bölüm konuyu kapatsın.
- Kanal adı, "abone ol", "beğen", "yorum yap" gibi çağrılar YOK.
- Yalnızca yerleşik, doğrulanabilir bilgi; emin olmadığın rakamı yazma. Sayıları seslendirmeye uygun yaz (ör. "1912", "iki bin iki yüz").
- Her parçanın görseli: gerçek tarihî/bilimsel bir özne varsa "photo": Wikimedia Commons'ta aranacak kısa İNGİLİZCE sorgu
  (ör. "RMS Titanic 1912", "Trieste bathyscaphe"); fotoğrafı olamayacak sahneler için "ai": İngilizce, yazısız, tek sahne tarifi.
  En az yarısı "photo" olsun. İkisinden biri mutlaka dolu.
Sadece JSON döndür:
{{"title":"≤70 karakter merak uyandıran başlık","description":"2-3 cümle açıklama","tags":["..."],
 "chapters":[{{"title":"kısa bölüm adı","segments":[{{"say":"...","photo":"... veya null","ai":"... veya null"}}]}}],
 "claims":["videodaki doğrulanabilir her somut iddia, Türkçe, tek tek"]}}"""
    if err:
        p += f"\n\nÖNCEKİ DENEME GEÇERSİZDİ, düzelt: {err}"
    return p


def validate(sc):
    ch = sc.get("chapters") or []
    if not 5 <= len(ch) <= 8:
        raise ValueError(f"{len(ch)} bölüm (5-8 olmalı)")
    words = 0
    for c in ch:
        segs = [s for s in c.get("segments") or [] if str(s.get("say") or "").strip()]
        if len(segs) < 3:
            raise ValueError(f"'{c.get('title')}' bölümünde {len(segs)} parça")
        for s in segs:
            if not (s.get("photo") or s.get("ai")):
                s["ai"] = s["say"][:200]
        c["segments"] = segs
        words += sum(len(s["say"].split()) for s in segs)
    if words < 700:
        raise ValueError(f"toplam {words} kelime (en az 1150 hedef)")
    sc["words"] = words
    return sc


def script(konu, tarz):
    from . import ideas
    err = None
    for _ in range(2):
        try:
            return validate(ideas._json(ideas._ask(_prompt(konu, tarz, err))))
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:200]}"
            print("uzun senaryo geçersiz:", err)
    raise RuntimeError(f"uzun senaryo üretilemedi ({err})")


# ---------------------------------------------------------------- görseller
def visuals(sc, d):
    """Her parçaya bir görsel yolu yazar (seg['img']). Sıra: Wikimedia fotoğrafı -> AI (bütçe) -> önceki görsel."""
    from . import photos, imggen
    ai_used, last, credits = 0, None, []
    for i, seg in enumerate(s for c in sc["chapters"] for s in c["segments"]):
        img = None
        if seg.get("photo"):
            meta = photos.cached(seg["photo"]) or photos.fetch(seg["photo"])
            if meta:
                img = os.path.join(photos.DIR, meta["file"])
                credits.append(photos.credit_line(meta))
        if not img and ai_used < AI_MAX:
            p = f"{d}/ai{i}.jpg"
            try:
                imggen.generate(seg.get("ai") or seg.get("photo") or seg["say"][:200], p, style=STYLE_L, size=(1344, 768))
                img, ai_used = p, ai_used + 1
                seg["ai_img"] = True
            except Exception as e:
                print(f"uzun görsel üretilemedi (parça {i}): {str(e)[:120]}")
        seg["img"] = img or last
        last = seg["img"] or last
    first = next((s["img"] for c in sc["chapters"] for s in c["segments"] if s["img"]), None)
    if not first:
        raise RuntimeError("hiç görsel bulunamadı")
    for c in sc["chapters"]:
        for s in c["segments"]:
            s["img"] = s["img"] or first
    sc["credits"] = list(dict.fromkeys(credits))
    sc["ai_count"] = ai_used
    print(f"uzun görseller: {sum(1 for c in sc['chapters'] for s in c['segments'])} parça, {ai_used} AI, {len(sc['credits'])} fotoğraf kaynağı")
    return sc


# ---------------------------------------------------------------- ses
def voice(text, path):
    """Bölüm seslendirmesi: Gemini (varsa) -> edge-tts. wav/mp3 yolu döndürür."""
    from . import tts
    text = tts.clean(text)
    if tts.GEMINI_KEY:
        try:
            tts._gemini(text, path + ".wav")
            return path + ".wav"
        except Exception as e:
            print(f"uzun: Gemini olmadı ({str(e)[:120]}), edge-tts")
    import asyncio, edge_tts
    asyncio.run(edge_tts.Communicate(text, tts.VOICE).save(path + ".mp3"))
    return path + ".mp3"


def duration(path):
    from . import tts
    return tts._duration(path)


# ---------------------------------------------------------------- kurgu
MOVES = [  # (zoom, x, y) ifadeleri; N = kare sayısı
    ("1+0.12*on/{N}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),            # yavaş yaklaş
    ("1.12-0.12*on/{N}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),         # yavaş uzaklaş
    ("1.12", "(iw-iw/zoom)*on/{N}", "ih/2-(ih/zoom/2)"),                  # soldan sağa
    ("1.12", "(iw-iw/zoom)*(1-on/{N})", "ih/2-(ih/zoom/2)"),              # sağdan sola
]


def card(text, path, sub=None):
    """Bölüm başlığı: sol altta yarı saydam bant + yazı (PNG, şeffaf)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 64)
    fs = ImageFont.truetype(FONT, 34)
    tw = g.textlength(text, font=f)
    g.rectangle([0, H - 260, int(tw) + 200, H - 120], fill=(6, 14, 26, 190))
    g.rectangle([0, H - 260, 14, H - 120], fill=(255, 176, 32, 255))
    if sub:
        g.text((80, H - 250), sub, font=fs, fill=(255, 176, 32, 255))
    g.text((80, H - 205), text, font=f, fill=(255, 255, 255, 255))
    im.save(path)
    return path


def segment(img, dur, out, k, overlay=None):
    n = max(1, round(dur * FPS))
    z, x, y = (e.format(N=n) for e in MOVES[k % len(MOVES)])
    fl = (f"[0:v]scale={W * 4 // 3}:{H * 4 // 3}:force_original_aspect_ratio=increase,crop={W * 4 // 3}:{H * 4 // 3},setsar=1,"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS},"
          f"fade=t=in:d=0.35,fade=t=out:st={max(0, dur - 0.35):.2f}:d=0.35,format=yuv420p[v]")
    ins = ["-i", img]
    if overlay:
        ins += ["-loop", "1", "-t", f"{dur:.2f}", "-i", overlay]
        fl = fl.replace("[v]", "[b]") + (";[1:v]format=rgba,fade=t=in:st=0.4:d=0.5:alpha=1,"
                                          f"fade=t=out:st={min(4.0, dur - 0.6):.2f}:d=0.5:alpha=1[o];[b][o]overlay=0:0:shortest=1,format=yuv420p[v]")
    _ff(*ins, "-filter_complex", fl, "-map", "[v]", "-frames:v", str(n), "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", out)
    return out


def _concat(paths, out, d):
    lst = os.path.join(d, f"list_{os.path.basename(out)}.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in paths)
    _ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out)
    return out


def render(sc, d, voice_fn=voice):
    """Bölüm bölüm: ses -> parça süreleri (kelime oranıyla) -> Ken Burns parçaları. Son dosya + bölüm zaman damgaları."""
    vids, auds, stamps, t, k = [], [], [], 0.0, 0
    for ci, c in enumerate(sc["chapters"]):
        a = voice_fn(" ".join(s["say"] for s in c["segments"]), f"{d}/v{ci}")
        total = duration(a) + 0.6                       # bölüm sonunda kısa nefes
        words = [len(s["say"].split()) for s in c["segments"]]
        durs = [total * w / sum(words) for w in words]
        stamps.append((t, c["title"]))
        segs = []
        for si, (s, dur) in enumerate(zip(c["segments"], durs)):
            ov = card(c["title"], f"{d}/card{ci}.png", sub=f"BÖLÜM {ci + 1}") if si == 0 else None
            segs.append(segment(s["img"], dur, f"{d}/s{ci}_{si}.mp4", k, ov))
            k += 1
        vids.append(_concat(segs, f"{d}/c{ci}.mp4", d))
        pad = f"{d}/a{ci}.wav"
        _ff("-i", a, "-af", f"aresample=44100,apad=whole_dur={total:.3f}", "-ac", "1", pad)
        auds.append(pad)
        t += sum(round(x * FPS) for x in durs) / FPS
        print(f"uzun: bölüm {ci + 1}/{len(sc['chapters'])} hazır ({total:.0f} sn)")
    video = _concat(vids, f"{d}/video.mp4", d)
    voice_all = f"{d}/voice.wav"
    _ff("-f", "concat", "-safe", "0", "-i", _wavlist(auds, d), "-c", "pcm_s16le", voice_all)
    return video, voice_all, stamps


def _wavlist(paths, d):
    lst = f"{d}/aud.txt"
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in paths)
    return lst


def finish(video, voice_all, title, d):
    from . import music
    total = duration(voice_all)
    bed = music.make({"scenes": [{"dur": total}]}, title)
    audio = music.mix(bed, voice_all) if bed else voice_all
    out = f"{d}/uzun.mp4"
    _ff("-i", video, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
        "-movflags", "+faststart", out)
    return out


def preview(src, d, limit_mb=48):
    """Telegram için 480p önizleme (bot sınırı 50 MB)."""
    total = duration(src)
    kbps = max(250, int(limit_mb * 8 * 1024 * 0.92 / total) - 64)
    out = f"{d}/onizleme.mp4"
    _ff("-i", src, "-vf", "scale=854:480", "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k",
        "-bufsize", f"{kbps * 2}k", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", out)
    return out


def stamp(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def description(sc, stamps):
    lines = [sc.get("description", ""), ""] + [f"{stamp(t)} {name}" for t, name in stamps]
    if sc.get("ai_count"):
        lines += ["", "Bazı illüstrasyonlar yapay zekâ ile üretilmiştir."]
    if sc.get("credits"):
        lines += ["", "Görseller: Wikimedia Commons"] + sc["credits"][:30]
    return "\n".join(lines)[:4900]


def run():
    import datetime as dt, requests, uuid, yaml
    from . import notify, storage
    ch = yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][0]
    cfg = ch.get("uzun") or {}
    first = ((ch.get("fragman") or {}).get("adaylar") or [{}])[0]
    konu, tarz = cfg.get("konu") or first.get("konu"), cfg.get("tarz") or first.get("tarz", "belgesel")
    print("uzun video:", konu, "/", tarz)
    d = tempfile.mkdtemp()
    sc = script(konu, tarz)
    print(f"uzun senaryo: {sc['title']} | {len(sc['chapters'])} bölüm, {sc['words']} kelime")
    visuals(sc, d)
    video, voice_all, stamps = render(sc, d)
    out = finish(video, voice_all, sc["title"], d)
    total = duration(out)
    desc = description(sc, stamps)
    key = f"uzun/{dt.date.today().isoformat()}-{uuid.uuid4().hex[:6]}.mp4"
    storage.put_file(out, key)
    meta = storage.load_meta()
    meta.setdefault("uzun", []).append({"key": key, "title": sc["title"], "description": desc, "tags": sc.get("tags", []),
                                        "konu": konu, "tarz": tarz, "sure": round(total), "claims": sc.get("claims", []),
                                        "created": dt.datetime.now().isoformat(), "status": "test"})
    storage.save_meta(meta)
    pv = preview(out, d)
    cap = f"🎬 UZUN VİDEO TESTİ (yayınlanmadı) {stamp(total)}\n{sc['title']}\n\n" + "\n".join(f"{stamp(t)} {n}" for t, n in stamps)
    try:
        with open(pv, "rb") as f:
            r = requests.post(f"{notify.API}/sendVideo", data={"chat_id": notify.chat(), "caption": cap[:1000], "supports_streaming": True},
                              files={"video": f}, timeout=600)
        print("telegram önizleme:", r.status_code)
        if r.status_code >= 400:
            notify.info(cap + f"\n\n(önizleme gönderilemedi: HTTP {r.status_code}; tam kalite depoda: {key})")
    except Exception as e:
        notify.info(cap + f"\n\n(önizleme gönderilemedi: {type(e).__name__})")
    print(f"uzun video hazır: {stamp(total)}, {os.path.getsize(out) // 1_000_000} MB, depo anahtarı {key}")
    return out
