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


class BrokenVideo(Exception):
    """Videonun temel parçası (görsel vb.) üretilemedi: yarım video yayınlanmasın."""


class LowScore(Exception):
    """Öz denetim puanı son videoların en iyisinin belirgin altında: render etmeden önce fikri yenile."""


def render(ch, idea):
    if ch["video"].get("engine", "blueprint") == "blueprint":
        return _render_blueprint(ch, idea)
    return _render_ai(ch, idea)


def _render_blueprint(ch, idea):
    """Ücretsiz yerel çizim motoru: sahne spec'i -> mp4. Seslendirme isteğe bağlı (video.voice)."""
    from . import render_scenes, tts, ideas
    spec = idea["spec"]
    try:                                                   # illüstrasyon sahneleri: tema stilinde yapay zekâ görseli
        from . import illus, render_scenes as _rs
        n = illus.resolve(spec, _rs.load_brand(spec.get("brand_id", "hat_atolyesi")).get("img_style", "cinematic digital painting"))
        if n:
            idea["ai_images"] = True
        if illus.missing(spec):                            # görselsiz illüstrasyon sahnesi = kötü video: üretme
            raise BrokenVideo(f"{illus.missing(spec)} illüstrasyon üretilemedi")
    except BrokenVideo:
        raise
    except Exception as e:
        print(f"illüstrasyonlar alınamadı ({type(e).__name__}: {str(e)[:120]})")
    try:                                                   # gerçek fotoğrafları (Wikimedia Commons, telifsiz) indir
        from . import photos
        idea["photo_credits"] = photos.resolve(spec)
    except Exception as e:
        print(f"fotoğraflar alınamadı ({type(e).__name__})")
    if ch["video"].get("self_review", True) and not idea.get("fallback"):     # öz denetim: kareleri gör, düzelt
        try:
            sheet = render_scenes.contact_sheet(spec, os.path.abspath("_onizleme.jpg"))   # çalışma klasöründe: Claude Read izni
            ideas.LAST_SCORE = None
            fixed, fixes = ideas.critique(spec, sheet, idea.get("notes"))
            if ideas.LAST_SCORE:
                idea.update(ideas.LAST_SCORE)
                bar = idea.get("quality_bar")              # son 5 videonun en iyisi - 1
                if bar and idea["score"] < bar and not idea.get("retried"):
                    raise LowScore(f"{idea['score']}/10 < hedef {bar}/10")
            if fixed:
                spec = idea["spec"] = fixed
                try:                                       # denetçi yeni sahne/fotoğraf eklediyse onları da hazırla
                    from . import illus, render_scenes as _rs
                    illus.resolve(spec, _rs.load_brand(spec.get("brand_id", "hat_atolyesi")).get("img_style", "cinematic digital painting"))
                    from . import photos
                    idea["photo_credits"] = list(dict.fromkeys((idea.get("photo_credits") or []) + photos.resolve(spec)))
                except Exception as e:
                    print(f"fotoğraflar alınamadı ({type(e).__name__})")
                idea["fixes"] = fixes
                print("öz denetim düzeltti:", fixes)
        except LowScore:
            raise
        except Exception as e:
            print(f"öz denetim yapılamadı ({type(e).__name__})")
    audio = tts.synth(spec, ch["video"].get("voice_name")) if ch["video"].get("voice") else None   # süreleri konuşmaya göre uzatabilir
    if audio and ch["video"].get("mascot", True):           # maskotun ağzı yalnızca konuşmayı izlesin (müzik eklenmeden önce)
        try:
            spec["mouth"] = render_scenes.mouth_envelope(audio)
        except Exception as e:
            print(f"maskot ağız zarfı alınamadı ({type(e).__name__})")
    spec["mascot"] = ch["video"].get("mascot", True)
    if ch["video"].get("music", True):
        from . import music
        audio = music.mix(music.make(spec, idea.get("title", "")), audio)
    out = f"{tempfile.mkdtemp()}/final.mp4"
    return render_scenes.render_spec(spec, out, audio)


def _render_ai(ch, idea):
    d = tempfile.mkdtemp()
    raw, out = f"{d}/raw.mp4", f"{d}/final.mp4"
    _provider_generate(idea["visual_prompt"], ch["video"]["duration_sec"], ch["video"]["aspect"], raw)
    # Seslendirme: TTS sağlayıcısı eklenince burada ses dosyası üretilip birleştirilir.
    # Şimdilik ffmpeg ile videoyu yeniden kodla (platform uyumu).
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", raw, "-c:v", "libx264", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True)
    return out
