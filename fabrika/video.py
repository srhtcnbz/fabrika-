"""AI video sağlayıcısı: değiştirilebilir adaptör. Varsayılan: fal.ai (REST).
Başka sağlayıcıya geçmek için sadece _provider_generate fonksiyonunu değiştir."""
import copy, os, subprocess, tempfile, requests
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
    """Videonun temel parçası (illüstrasyon vb.) üretilemedi: yarım video yayınlanmasın."""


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
                               suggest=not idea.get("fallback") and not spec.get("story_locked"), ch=ch)
        photos.apply_credits(idea, lines, ch.get("language", "tr"))
        if lines:
            print(f"fotoğraf kaynakları: {len(lines)}")
    except Exception as e:
        print(f"fotoğraf adımı atlandı ({type(e).__name__})")


def _ai_clip_enabled():
    if os.environ.get("FABRIKA_AI_CLIP", "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    return bool((FAL_KEY or os.environ.get("FAL_KEY")) and (FAL_MODEL or os.environ.get("FAL_VIDEO_MODEL")))


def _ai_clip_max():
    try:
        return max(0, min(2, int(os.environ.get("FABRIKA_AI_CLIP_MAX", "1"))))
    except ValueError:
        return 1


def ai_clip_fallback(spec):
    """Stok videoda eşleşmeyen illus sahnelerine (en fazla FABRIKA_AI_CLIP_MAX adet) fal.ai üzerinden 5 sn hareketli klip üretir.
    Fail-open: hata olursa sessizce statik görsel adımına düşer."""
    limit = _ai_clip_max() if _ai_clip_enabled() else 0
    if limit <= 0:
        return 0
    import hashlib
    from . import stock, belgesel
    done = 0
    for sc in spec.get("scenes", []):
        if done >= limit:
            break
        if sc.get("type") != "illus" or sc.get("frames") or sc.get("src") or not sc.get("stock") or not sc.get("prompt"):
            continue
        prompt = belgesel.visual_prompt(spec, sc).strip()
        need = float(sc.get("dur", 5))
        key = "ai_" + hashlib.md5(f"{prompt}|{round(need, 1)}".encode()).hexdigest()[:10]
        try:
            tmp_mp4 = os.path.join(tempfile.mkdtemp(), "ai.mp4")
            _provider_generate(prompt, 5, "9:16", tmp_mp4)
            frames = stock.extract_frames_from_file(tmp_mp4, key, need, start=0.0, max_dur=6.0)
            if frames:
                sc["frames"], sc["fps_v"], sc["src"], sc["ai_clip"] = frames, stock.FPS, frames[0], True
                done += 1
                print(f"yapay zekâ hareketli klip: {sc['stock']} -> {len(frames)} kare")
        except Exception as e:
            print(f"yapay zekâ klip atlandı ({sc.get('stock')}): {type(e).__name__}: {str(e)[:120]}")
    return done


def kaynak_yaz(idea, spec):
    """Açıklamadaki çekim kaynakları yalnız SON hâlde ekranda olan çekimler (25 Ara: her düzeltme turu, artık kullanılmayan çekimlerin
    kaynağını da ekliyordu)."""
    kaynak = list(dict.fromkeys(sc["_credit"] for sc in spec.get("scenes", []) if sc.get("frames") and sc.get("_credit")))
    if kaynak:
        idea["stock_credits"] = kaynak
        idea["caption"] = (str(idea.get("caption") or "").strip() + "\n\n" + " · ".join(kaynak)).strip()


def _illus_step(idea, spec, exclude_stock=None, onceki=None):
    """illus sahnelerinin yapay zekâ görsellerini üret. Görseli çıkmayan sahne kalırsa BrokenVideo (yarım video yayınlanmaz)."""
    from . import stock, ideas, belgesel, standartlar
    belgesel.prepare_visuals(spec)
    stock.resolve(spec, ideas._ask, exclude=exclude_stock)
    if onceki and standartlar.sinema(spec):
        geri = belgesel.keep_footage(spec, onceki)
        if geri:
            print(f"gerçek çekim korundu: {geri} sahnede önceki turun görüntüsü geri kondu")
    if ai_clip_fallback(spec):
        idea["ai_clips"] = True
    if not any(sc.get("type") == "illus" for sc in spec.get("scenes", [])):
        return
    from . import illus, render_scenes
    from .look import resolve_look
    brand = render_scenes.load_brand(spec.get("brand_id", "hat_atolyesi"))
    if illus.resolve(spec, illus.style_for(brand, resolve_look(spec, brand))):
        idea["ai_images"] = True
    if standartlar.sinema(spec):
        illus.kanca_sec(spec, illus.style_for(brand, resolve_look(spec, brand)), ideas._ask)
    if illus.missing(spec):                                # görsel hiçbir sağlayıcıdan çıkmadı (kota/sınır): fotoğraflı sahneyle devam, video günü kaçmasın
        print(f"görsel kotası bitti: {illus.to_photo_fallback(spec)} sahne Wikimedia fotoğrafına çevrildi")
        idea["gorsel_kota"] = True
    if illus.missing(spec):
        raise BrokenVideo(f"{illus.missing(spec)} illüstrasyon üretilemedi")


def _render_blueprint(ch, idea):
    """Ücretsiz yerel çizim motoru: sahne spec'i -> mp4. Seslendirme isteğe bağlı (video.voice)."""
    from . import render_scenes, tts, ideas, review_stall, imggen, belgesel
    from .timing import phase
    spec = idea["spec"]
    if belgesel.active(spec) and idea.get("fallback"):
        raise BrokenVideo("Belgesel senaryosu doğrulanamadı; genel yedek metin yayınlanmayacak.")
    if "fps" not in spec and ch["video"].get("fps"):          # isteğe bağlı kare hızı (varsayılan 30)
        spec["fps"] = int(ch["video"]["fps"])
    _illus_step(idea, spec)                                   # yapay zekâ illüstrasyonları (öz denetim de görsün)
    _photos_step(ch, idea, spec)                              # öz denetim fotoğrafları da görsün: önce indir
    if ch["video"].get("self_review", True) and not idea.get("fallback") and not idea.get("ikiz"):     # ikiz video Türkçede denetlendi, çekimleri değişmesin; öz denetim: kareleri gör, düzelt
        try:
            rounds = int(ch["video"].get("review_rounds", 2))     # puanla -> düzelt -> yeniden puanla. 25 Ara: 8 üçüncü puanın 0'ı ikinciyi geçti, her tur 3-5 görsel kotası yiyor
            rejected_stock = set()
            en_iyi = None                                         # (puan, spec, zayıf yönler): düzeltme puanı düşürürse bu sürüme dönülür
            for tur in range(rounds):
                sheet = render_scenes.contact_sheet(spec, os.path.abspath("_onizleme.jpg"))   # çalışma klasöründe: Claude Read izni
                ideas.LAST_SCORE = None
                with phase("self_review"):
                    fixed, fixes = ideas.critique(spec, sheet, idea.get("notes"))
                if ideas.LAST_SCORE:
                    idea.update(ideas.LAST_SCORE)
                    idea.setdefault("score_turlar", []).append(idea["score"])
                    if en_iyi and idea["score"] < en_iyi[0]:      # 24 Ara: 6 -> 5 düşen sürüm yayınlanıyordu
                        print(f"öz denetim: düzeltme puanı düşürdü ({en_iyi[0]} -> {idea['score']}), önceki sürüme dönüldü")
                        idea["score"], spec, idea["weak"] = en_iyi
                        idea["spec"] = spec
                        break
                    en_iyi = (idea["score"], copy.deepcopy(spec), idea.get("weak"))
                if not fixed or tur == rounds - 1:                # son turda düzeltme yok: yayınlanan sürüm her zaman puanlanan sürümdür
                    break
                if review_stall.slow_enabled() and review_stall.skip_fix(idea.get("score_turlar"), fixed, imggen.slow()):
                    print(f"öz denetim: puan yükselmedi, {review_stall.pending_images(fixed)} yeni görsel yavaş sağlayıcıda üretilecekti; düzeltme atlandı")
                    break
                kept = {sc.get("_stock_id") for sc in fixed.get("scenes", []) if sc.get("_stock_id") and sc.get("frames")}
                for sc in spec.get("scenes", []):
                    if sc.get("_stock_id") and sc["_stock_id"] not in kept:
                        rejected_stock.add(sc["_stock_id"])
                onceki, spec = spec, fixed
                idea["spec"] = fixed
                idea["fixes"] = (idea.get("fixes") or []) + fixes
                _illus_step(idea, spec, exclude_stock=rejected_stock, onceki=onceki)   # denetçi yeni illüstrasyon/stok istediyse reddedilenleri atlayarak üret
                _photos_step(ch, idea, spec)                  # eleştiri sahneleri değiştirdiyse yeni aramaları da al, kaynakları güncelle
                print(f"öz denetim düzeltti (tur {tur + 1}):", fixes)
                if tur < rounds - 1 and review_stall.enabled() and review_stall.stalled(idea.get("score_turlar")):
                    print("öz denetim: puan yükselmedi, kalan turlar atlandı")     # [5,5,5] gibi boşa turlar süre/LLM yer
                    if ideas.LAST_SCORE:
                        idea["score_not"] = "son düzeltme puanlanmadı"
                    break
            print("öz puan turları:", idea.get("score_turlar"))
            if idea.get("score") is not None:
                bar = max(idea.get("quality_bar") or 0, ch.get("min_score") or 0)   # son en iyilerin bir altı ya da kanal alt sınırı
                if not idea.get("retried") and review_stall.needs_retry(idea["score"], bar, imggen.slow()):
                    raise LowScore(f"{idea['score']}/10 < hedef {bar}/10")
        except (LowScore, BrokenVideo):
            raise
        except Exception as e:
            print(f"öz denetim yapılamadı ({type(e).__name__})")
    kaynak_yaz(idea, spec)
    from . import ikiz
    idea["tarif"] = ikiz.tarif(idea, spec)                    # öteki dildeki ikizi için: süre uzatma ve çekim bölmeden önceki son hâl
    with phase("tts"):
        audio = tts.synth(spec, ch["video"].get("voice_name")) if ch["video"].get("voice") else None   # süreleri konuşmaya göre uzatabilir
        if not audio and ch["video"].get("voice") and belgesel.active(spec):
            raise BrokenVideo("Belgesel seslendirilemedi; sessiz yayın engellendi.")
    opening = belgesel.opening_note(spec) if audio else ""
    if opening:
        print(opening)
    try:                                                       # uzun sahneleri iki çekime böl (ses değişmez, kesim sıklığı artar)
        from . import shots
        shots.split_long(spec)
    except Exception as e:
        print(f"çekim bölme atlandı ({type(e).__name__})")
    if audio and ch["video"].get("mascot", True) and not idea.get("no_mascot"):           # maskotun ağzı yalnızca konuşmayı izlesin (müzik eklenmeden önce)
        try:
            spec["mouth"] = render_scenes.mouth_envelope(audio, render_scenes.resolve_fps(spec))
        except Exception as e:
            print(f"maskot ağız zarfı alınamadı ({type(e).__name__})")
    spec["mascot"] = ch["video"].get("mascot", True) and not idea.get("no_mascot")   # no_mascot: maskot A/B testi (main.mascot_off)
    if belgesel.apply_opening(spec, idea.get("acilis")):                             # açılış A/B testi (belgesel.opening_mode)
        print("açılış testi: hızlı açılış (ilk 0,7 sn yakından açılır)")
    from . import music, standartlar
    spec["ritim"] = "sinema" if standartlar.sinema(spec) else standartlar.ritim_sec(idea.get("ritim"), idea.get("series"))   # konuya göre tempo/geçiş/efekt profili
    spec["seed"] = idea.get("title", "")
    idea["ritim"] = spec["ritim"]
    print("ritim profili:", spec["ritim"])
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