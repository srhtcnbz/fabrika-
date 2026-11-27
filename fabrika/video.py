"""AI video sağlayıcısı: değiştirilebilir adaptör. Varsayılan: fal.ai (REST).
Başka sağlayıcıya geçmek için sadece _provider_generate fonksiyonunu değiştir."""
import os, subprocess, tempfile, requests
import imageio_ffmpeg                      # pip ile gelen hazır ffmpeg (apt gerekmez)

FAL_KEY = os.environ.get("FAL_KEY")
FAL_MODEL = os.environ.get("FAL_VIDEO_MODEL")   # örn. kullanmak istediğin text-to-video model yolu


def _provider_generate(prompt, seconds, aspect, out_path):
    if not (FAL_KEY and FAL_MODEL):
        raise RuntimeError("FAL_KEY ve FAL_VIDEO_MODEL secret olarak tanımlanmalı")
    r = requests.post(f"https://fal.run/{FAL_MODEL}",
                      headers={"Authorization": f"Key {FAL_KEY}"},
                      json={"prompt": prompt, "duration": seconds, "aspect_ratio": aspect},
                      timeout=600)
    r.raise_for_status()
    url = r.json()["video"]["url"]
    open(out_path, "wb").write(requests.get(url, timeout=300).content)


class LowScore(Exception):
    """Öz denetim puanı son videoların en iyisinin belirgin altında: render etmeden önce fikri yenile."""


def render(ch, idea):
    if ch["video"].get("engine", "blueprint") == "blueprint":
        return _render_blueprint(ch, idea)
    return _render_ai(ch, idea)


def _photos_step(ch, idea, spec):
    """Wikimedia fotoğraflarını önbelleğe al + kaynakları idea["caption"]'a ekle. FAIL-OPEN: asla üretimi durdurmaz."""
    try:
        from . import photos
        lines = photos.resolve(spec, title=idea.get("title", ""), claims=idea.get("claims", []),
                               suggest=not idea.get("fallback"), ch=ch)
        photos.apply_credits(idea, lines, ch.get("language", "tr"))
        if lines:
            print(f"fotoğraf kaynakları: {len(lines)}")
    except Exception as e:
        print(f"fotoğraf adımı atlandı ({type(e).__name__})")


def _render_blueprint(ch, idea):
    """Ücretsiz yerel çizim motoru: sahne spec'i -> mp4. Seslendirme isteğe bağlı (video.voice)."""
    from . import render_scenes, tts, ideas
    from .timing import phase
    spec = idea["spec"]
    if "fps" not in spec and ch["video"].get("fps"):          # isteğe bağlı kare hızı (varsayılan 30)
        spec["fps"] = int(ch["video"]["fps"])
    _photos_step(ch, idea, spec)                              # öz denetim fotoğrafları da görsün: önce indir
    if ch["video"].get("self_review", True) and not idea.get("fallback"):     # öz denetim: kareleri gör, düzelt
        try:
            sheet = render_scenes.contact_sheet(spec, os.path.abspath("_onizleme.jpg"))   # çalışma klasöründe: Claude Read izni
            ideas.LAST_SCORE = None
            with phase("self_review"):
                fixed, fixes = ideas.critique(spec, sheet, idea.get("notes"))
            if ideas.LAST_SCORE:
                idea.update(ideas.LAST_SCORE)
                bar = idea.get("quality_bar")              # son 5 videonun en iyisi - 1
                if bar and idea["score"] < bar and not idea.get("retried"):
                    raise LowScore(f"{idea['score']}/10 < hedef {bar}/10")
            if fixed:
                spec = idea["spec"] = fixed
                idea["fixes"] = fixes
                _photos_step(ch, idea, spec)                  # eleştiri sahneleri değiştirdiyse yeni aramaları da al, kaynakları güncelle
                print("öz denetim düzeltti:", fixes)
        except LowScore:
            raise
        except Exception as e:
            print(f"öz denetim yapılamadı ({type(e).__name__})")
    with phase("tts"):
        audio = tts.synth(spec, ch["video"].get("voice_name")) if ch["video"].get("voice") else None   # süreleri konuşmaya göre uzatabilir
    if audio and ch["video"].get("mascot", True):           # maskotun ağzı yalnızca konuşmayı izlesin (müzik eklenmeden önce)
        try:
            spec["mouth"] = render_scenes.mouth_envelope(audio, render_scenes.resolve_fps(spec))
        except Exception as e:
            print(f"maskot ağız zarfı alınamadı ({type(e).__name__})")
    spec["mascot"] = ch["video"].get("mascot", True)
    from . import music, standartlar
    if ch["video"].get("music", True):
        audio = music.mix(music.make(spec, idea.get("title", "")), audio, music.make_sfx(spec))   # müzik + kesimlerde SFX vuruşu + LUFS normalizasyonu
        if music.LAST_MIX.get("vmr_db") is not None:          # konuşma ile arka plan farkı (dB): ölçülen kalite metriği
            idea["ses_farki_db"] = music.LAST_MIX["vmr_db"]
            if idea["ses_farki_db"] < music.VMR_MIN_DB:
                print(f"UYARI: konuşma arka plandan yalnızca {idea['ses_farki_db']} dB önde (hedef >= {music.VMR_MIN_DB})")
    elif audio:
        audio = music.normalize(audio)                          # müziksiz de aynı ses seviyesi standardı
    idea["kalite_spec"] = standartlar.kontrol_spec(spec)         # render öncesi spec denetimi (tts süreleri uygulanmış)
    out = f"{tempfile.mkdtemp()}/final.mp4"
    with phase("render"):
        clip = render_scenes.render_spec(spec, out, audio)
    _kalite_kapisi(ch, idea, clip, spec)
    return clip


def _kalite_kapisi(ch, idea, clip, spec):
    """Render sonrası otomatik kalite kontrol (ffprobe/ffmpeg). video.quality_gate: warn (varsayılan, yalnızca uyarı) | fail (eşik altı = hata)
    | off. Ölçüm hatası üretimi asla durdurmaz (fail-open); sonuç idea["kalite"] içinde özetlenir."""
    mode = ch["video"].get("quality_gate", "warn")
    if mode == "off":
        return
    try:
        from . import kalite_kontrol
        rap = kalite_kontrol.olc(clip, spec)
    except Exception as e:
        print(f"kalite kontrol ölçülemedi ({type(e).__name__}: {str(e)[:120]})")
        return
    kotu = [r for r in rap["sonuclar"] if r["durum"] != "gecti"]
    idea["kalite"] = dict(gecti=rap["gecti"], ihlal=[f"{r['id']}:{r['durum']}" for r in kotu])
    kalite_kontrol.yazdir(rap)
    if mode == "fail" and not rap["gecti"]:
        raise RuntimeError("kalite kapısı: zorunlu standart(lar) sağlanmadı: " + ", ".join(r["id"] for r in kotu if r["durum"] == "basarisiz"))


def _render_ai(ch, idea):
    d = tempfile.mkdtemp()
    raw, out = f"{d}/raw.mp4", f"{d}/final.mp4"
    _provider_generate(idea["visual_prompt"], ch["video"]["duration_sec"], ch["video"]["aspect"], raw)
    # Seslendirme: TTS sağlayıcısı eklenince burada ses dosyası üretilip birleştirilir.
    # Şimdilik ffmpeg ile videoyu yeniden kodla (platform uyumu).
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", raw, "-c:v", "libx264", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True)
    return out
