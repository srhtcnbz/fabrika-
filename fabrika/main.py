"""Fabrika: tek pipeline, çok kanal. Komutlar: generate | review | publish | preflight
ideas/video/analytics yalnızca gereken komutta içe aktarılır: hafif poll işi Playwright/whisper kurmaz."""
import os, sys, yaml, json, uuid, datetime as dt
from . import storage, notify, publish_yt, publish_tt
from .timing import phase

TR = dt.timezone(dt.timedelta(hours=3))


def load_channels():
    with open("channels.yaml", encoding="utf-8") as stream:
        return yaml.safe_load(stream)["channels"]


def missing_settings(chans=None):
    """Yalnızca üretilecek kanalların motoruna göre gereken ayarlar (blueprint için FAL gerekmez)."""
    miss = []
    if not (os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")):
        miss.append("CLAUDE_CODE_OAUTH_TOKEN (Secrets) veya ANTHROPIC_API_KEY")
    if any(c["video"].get("engine", "blueprint") == "ai" for c in (chans or [])):
        if not os.environ.get("FAL_KEY"):
            miss.append("FAL_KEY (Secrets)")
        if not os.environ.get("FAL_VIDEO_MODEL"):
            miss.append("FAL_VIDEO_MODEL (Variables)")
    return miss


MAX_FAILS_PER_DAY = 4     # kanal başına günlük başarısız deneme sınırı (günde 5 video: birkaç düşüş günü durdurmasın)


def _due(q, now, force):
    """generate() ve preflight() için ortak karar: (due kanallar, extra). Hiçbir şeyi değiştirmez."""
    today = now.date().isoformat()
    chans = load_channels()
    first = chans[0]["id"]
    extra = lambda c: 1 if force and c["id"] == first else 0     # /uret: ilk kanala 1 ek video
    # 18 Ara: ham sayı yerine made_today. Ham sayıyla kota dolmuş görünüyor, düşük puanlı (yayınlanmayan) videonun yerine
    # yenisi hiç üretilmiyordu: 14 ve 17 Ara'da Türkçe kanal günü 5 yerine 4 yayınlanan videoyla kapattı.
    due = [c for c in chans if (now.hour >= c.get("generate_hour", 15) or extra(c))
           and made_today(q, c, today) < c["videos_per_day"] + extra(c)]
    return due, extra


def preflight():
    """Ağır generate işi gerekli mi? Poll işinin son adımı (review'dan SONRA: /uret meta'ya yazılmış olur).
    force_generate'i silmez; onu yalnızca generate() çalışırken tüketir."""
    meta = storage.load_meta()
    due, _ = _due(storage.load_queue(), dt.datetime.now(TR), bool(meta.get("force_generate", False)))
    val = "true" if due else "false"
    print(f"GENERATE={val}", flush=True)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"generate={val}\n")
    return bool(due)


def editorial_target(ch, mine):
    cycle = [name for row in ch["editorial_cycle"] for name in row]
    count = sum(1 for item in mine if item.get("editorial_target"))
    return cycle[count % len(cycle)], "yayın planı"


def generate():
    """Her kanal için günlük kota kadar video üret. Her adım hemen kaydedilir:
    video üretildikten sonra bir şey patlarsa aynı video için tekrar ödeme yapılmaz."""
    from . import ideas, video, analytics
    q = storage.load_queue()
    meta = storage.load_meta()
    now = dt.datetime.now(TR)
    today = now.date().isoformat()
    force = meta.pop("force_generate", False)
    if force:
        storage.save_meta(meta)                          # tek seferlik: hata olsa da tekrar tetiklenmesin
    due, extra = _due(q, now, force)
    missing = missing_settings(due)
    if due and missing:
        print("Eksik ayar:", ", ".join(missing))
        if force or meta.get("missing_notice") != today:          # günde bir kez telefona haber ver
            notify.info("⚠️ Fabrika video üretemiyor, GitHub'da şu ayarlar eksik:\n- " + "\n- ".join(missing)
                        + "\nEkleyince otomatik devam eder.")
            meta["missing_notice"] = today
            storage.save_meta(meta)
        return
    primary = load_channels()[0]["id"]                     # performans verisi ve kanal başlıkları yalnız ana (Türkçe) kanala ait
    busy = [False]
    for ch in load_channels():
        if ch not in due:
            continue
        if busy[0]:                                        # 13 Ara: çalışma başına tek video (iki kanal aynı işte 50 dk sınırını aşar); diğeri 30 dk sonra
            print(f"[{ch['id']}] bu çalışmada başka kanal üretti, sıradaki çalışmaya kaldı")
            continue
        # Daha önce üretilip Telegram'a gönderilememiş videoları tekrar göndermeyi dene
        for it in q:
            if it["channel"] == ch["id"] and it["status"] == "pending" and not it.get("notified"):
                notify.send_for_review(it, storage.get_file(it["video_key"]))
                it["notified"] = True
                storage.save_queue(q)
        made = made_today(q, ch, today)
        if made < ch["videos_per_day"] + extra(ch):          # 13 Ara: günde bir kez rakiplerin rekor kıran Shorts'larını tara (meta'yı ezmesin diye yerel kopyaya yaz)
            from . import outliers
            try:
                meta["outliers"] = outliers.run(ask=ideas._ask, notify_fn=notify.info)
            except Exception as e:
                print(f"rekor taraması atlandı ({type(e).__name__}: {str(e)[:120]})")
        ideas.OUTLIER[0] = __import__("fabrika.outliers", fromlist=["x"]).note(meta, ch.get("language", "tr"))
        fkey = f"{today}:{ch['id']}"
        for _ in range(min(ch["videos_per_day"] + extra(ch) - made, ch.get("max_per_run", 1))):   # çalışma başına 1 video: iş 50 dk sınırını aşmasın, videolar güne yayılsın
            if meta.get("fails", {}).get(fkey, 0) >= MAX_FAILS_PER_DAY:
                print(f"[{ch['id']}] bugün {MAX_FAILS_PER_DAY} başarısız deneme oldu, durduruldu")
                break
            busy[0] = True
            notes = meta.get("notes", []) if ch["id"] == primary else []
            ideas.PERF[0] = analytics.learn_block(meta, ch["id"], primary)
            basliklar = yapilan_basliklar(q, ch["id"]) + (meta.get("channel_titles", []) if ch["id"] == primary else [])
            ideas.HAVUZ[0] = ideas.havuz_guncelle((meta.get("havuz") or {}).get(ch["id"], ideas.HAVUZ_TOHUM.get(ch.get("language", "tr"), [])), [], basliklar)
            ideas.ADAYLAR[0] = []
            ideas.GUNDEM[0] = meta.get("gundem", []) if ch["id"] == primary and not ch.get("editorial_cycle") else []
            from . import fragman, spec as specmod
            fr = None if ch.get("editorial_cycle") else fragman.pick(ch, q, today)
            fr_max = (ch.get("fragman") or {}).get("max_sec", 58)
            ideas.FRAGMAN[0] = (fr, fr_max) if fr else None
            specmod.SHORTS_MAX_SEC = fr_max if fr else 40       # fragman ~1 dk; normal Shorts tavanı 40 sn
            if fr:
                print("fragman A/B adayı:", fr["id"], fr["konu"], "/", fr.get("tarz"))
            try:
                if fr:
                    raise StopIteration                           # fragman: seri seçimi yok, konu sabit
                from . import series as seriesmod
                from collections import Counter
                mine = [i for i in q if i["channel"] == ch["id"]]
                if ch.get("editorial_cycle"):
                    ideas.TARGET[0] = editorial_target(ch, mine)
                else:
                    made_c = Counter(i.get("series") for i in mine if i.get("series"))
                    ideas.TARGET[0] = seriesmod.pick([x for x in ch.get("series", []) if x.get("name") != "Yapay Zekâ Gündemi"],   # haber serisini yalnız ai_haber seçer (7 Ara: seçici "deneme" diye kendisi seçti)
                                                     meta.get("perf") or {}, ch.get("explore", 0.3),
                                                     seed=dt.date.today().toordinal() * 10 + len(mine), test=ch.get("series_test"),
                                                     made=dict(made_c)) if ch.get("series") else None   # seed videoya göre değişir: gün içinde 5 video aynı seriye düşmesin
                print("bugünün serisi:", ideas.TARGET[0])
            except StopIteration:
                ideas.TARGET[0] = None
            except Exception as e:
                print(f"seri seçimi atlandı ({type(e).__name__})")
            ideas.HABER[0] = None
            try:                                                   # Yapay Zekâ Gündemi: resmî duyuru varsa bu video haber videosu olur
                from . import ai_haber
                if not fr and ai_haber.due(ch, q, meta, today):
                    ideas.HABER[0] = ai_haber.find(meta, ai_haber.ask_web)
                    storage.save_meta(meta)
                    if ideas.HABER[0]:
                        ideas.TARGET[0] = (ai_haber.SERIES, "haber")
                        print("yapay zekâ gündemi:", ideas.HABER[0]["sirket"], "|", ideas.HABER[0]["baslik"], "|", ideas.HABER[0]["url"])
            except Exception as e:
                print(f"yapay zekâ gündemi atlandı ({type(e).__name__}: {str(e)[:120]})")
            cin = belgesel_due(ch, made, ideas.HABER[0], fr)
            ideas.CINEMA[0] = cin
            if cin:                                            # tema ve marka bu videoda sinema belgeseli (theme_of FABRIKA_THEME'i okur)
                os.environ["FABRIKA_THEME"] = BELGESEL_TEMA
                print("bu video: sinematik belgesel (gerçek stok çekim)")
            elif os.environ.get("FABRIKA_THEME") == BELGESEL_TEMA:
                os.environ.pop("FABRIKA_THEME")
            twin = _ikiz_idea(ch, meta, q, now.date(), made) if cin else None
            with phase("idea"):
                ideas.RECENT_FMT[0] = next((i.get("format") for i in reversed(q) if i["channel"] == ch["id"] and i.get("format") not in (None, "", "ikiz")), None)   # ikiz bir anlatım kalıbı değil: dönüşüm kaldığı yerden sürer
                ideas.RECENT[0] = [i["title"] for i in q if i["channel"] == ch["id"]][-6:]      # başlık kalıbı çeşitliliği için son başlıklar (sırayla)
                idea = twin or ideas.make_idea(ch, history=(yapilan_basliklar(q, ch["id"]) + (meta.get("channel_titles", []) if ch["id"] == primary else []))[-80:],
                                       notes=notes, best=meta.get("best"), scores=meta.get("scores"))
            haber = ideas.HABER[0]
            if haber:
                idea = ai_haber.finish(idea, haber)
            _belgesel(idea, cin)
            idea["notes"] = notes
            recent = [x["score"] for x in meta.get("scores", [])[-5:]]
            idea["quality_bar"] = max(recent) - 1 if recent else None       # kalite tabanı: son en iyilerin bir puan altı
            try:
                nom = mascot_off(ch, len([i for i in q if i["channel"] == ch["id"]]), today)
                idea["no_mascot"] = nom
                from . import belgesel as belgeselmod
                ac = belgeselmod.opening_mode(ch, len([i for i in q if i["channel"] == ch["id"]]), cin)   # açılış A/B testi: sırayla hızlı / sakin
                idea["acilis"] = ac
                if ac:
                    print("açılış testi kolu:", ac)
                try:
                    clip = video.render(ch, idea)
                except video.LowScore as low:                  # zayıf fikir: bir kez yeni fikirle dene
                    print("kalite kapısı:", low, "-> yeni fikir")
                    weak = idea.get("weak") or []
                    retry_notes = notes + [f"Önceki deneme '{idea['title'][:50]}' {idea.get('score')}/10 aldı; zayıf yönler: {'; '.join(weak)}. Bunları yapma."]
                    idea = ideas.make_idea(ch, history=[i["title"] for i in q if i["channel"] == ch["id"]][-50:] + [idea["title"]],
                                           notes=retry_notes, best=meta.get("best"), scores=meta.get("scores"))
                    idea.update(notes=notes, retried=True, no_mascot=nom, acilis=ac)
                    _belgesel(idea, cin)
                    if haber:
                        idea = ai_haber.finish(idea, haber)
                    clip = video.render(ch, idea)
            except Exception as e:
                meta.setdefault("fails", {})[fkey] = meta.get("fails", {}).get(fkey, 0) + 1
                meta["last_error"] = f"{now:%d.%m %H:%M} video üretimi: {type(e).__name__}"
                storage.save_meta(meta)
                notify.info(f"⚠️ Bugünkü video durduruldu ({type(e).__name__}: {str(e)[:160]}). Kötü video yayınlamak yerine sonraki çalışmada yeniden denenecek.")
                raise
            if not idea.get("ikiz"):                           # ikizin puanı kaynağınındır, ikinci kez sayılmaz
                _record_score(meta, idea, today)
            from . import series as seriesmod
            names = [x["name"] for x in ch.get("series", [])]
            sname = idea.get("series") if idea.get("series") in names else seriesmod.classify(ch.get("series", []), idea["title"])
            sno = seriesmod.next_no(meta, sname) if sname else None
            storage.save_meta(meta)
            key = f"videos/{ch['id']}/{uuid.uuid4().hex}.mp4"
            storage.put_file(clip, key)
            low = bool(ch.get("min_score")) and idea.get("score") is not None and idea["score"] < ch["min_score"] and not idea.get("fallback")
            auto = bool(ch.get("auto_publish")) and not idea.get("fallback") and not low   # yedek şablon / düşük puan kendiliğinden yayınlanmaz
            if low:
                notify.info(f"⚠️ Bugünkü video öz denetimde {idea.get('score')}/10 aldı (alt sınır {ch['min_score']}), yeniden denemede de geçemedi. "
                            "Yayınlamadım; beğenirsen videoyu bota ilet, yayınlarım.")
            if idea.get("ai_images"):                          # dürüstlük: illüstrasyonlar yapay zekâ ile üretildi
                idea["caption"] = idea.get("caption", "") + ("\n\nİllüstrasyonlar yapay zekâ ile üretilmiştir; bilgiler kaynaklarla doğrulanmıştır."
                                                             if ch.get("language", "tr") == "tr" else "\n\nSome illustrations are AI-generated.")
            item = dict(id=uuid.uuid4().hex[:8], channel=ch["id"], day=today,
                        status="approved" if auto else "pending", notified=False,
                        title=idea["title"], caption=idea["caption"], hashtags=idea["hashtags"],
                        claims=idea.get("claims", []), fallback=idea.get("fallback", False),
                        fixes=idea.get("fixes", []), fact_fixes=idea.get("fact_fixes", []), spec=idea.get("spec"), lang=ch.get("language", "tr"),
                        score=idea.get("score"), prev_score=idea.get("prev_score"), ses_farki_db=idea.get("ses_farki_db"),
                        theme=ideas.theme_of(ch), belgesel=cin, acilis=idea.get("acilis"), format="ikiz" if idea.get("ikiz") else ideas.LAST_FORMAT[0], ikiz=idea.get("ikiz"), voice=_voice(),
                        engine=os.environ.get("GITHUB_SHA", "")[:7], retried=bool(idea.get("retried")),
                        editorial_target=ideas.TARGET[0][0] if ch.get("editorial_cycle") and ideas.TARGET[0] and not idea.get("ikiz") else None,
                        series=sname, series_no=sno, ritim=idea.get("ritim"), fragman=fr["id"] if fr else None,
                        video_key=key, created=dt.datetime.now(TR).isoformat())
            fg = analytics.footage(item)                       # 22 Ara: gerçek çekim sahnesi sayısı; spec yayından sonra kuyruktan silinir, sayı kalsın
            if fg:
                item["real"], item["shots"] = fg
                item["nesil"], item["hook_real"] = analytics.NESIL, bool((item.get("spec") or {}).get("scenes", [{}])[0].get("frames"))
                print(f"gerçek çekim: {fg[0]}/{fg[1]} sahne")
            if haber:                                          # işlenen duyuru bir daha seçilmesin
                item["haber"] = idea.get("haber")
                meta.setdefault("ai_haber_used", []).append(haber["url"])
                meta["ai_haber_used"] = meta["ai_haber_used"][-60:]
                storage.save_meta(meta)
            from . import ikiz
            if idea.get("ikiz"):
                ikiz.kullanildi(meta, idea["ikiz"])
                storage.save_meta(meta)
            item["low"] = low                                 # düşük puanlı (yayınlanmayan) video günlük kotadan sayılmaz: made_today
            q.append(item)
            storage.save_queue(q)                              # önce kaydet, sonra bildir
            if ideas.ADAYLAR[0]:                               # 25 Ara: kaybeden güçlü açılışlar sonraki yarışa
                meta.setdefault("havuz", {})[ch["id"]] = ideas.havuz_guncelle(ideas.HAVUZ[0], ideas.ADAYLAR[0], basliklar + ([] if low and item["title"] in ideas.HAVUZ[0] else [item["title"]]))
                storage.save_meta(meta)
            if ikiz.sakla(meta, item, idea.get("tarif")):
                storage.save_meta(meta)
            with phase("notify"):
                notify.send_for_review(item, clip, auto=auto)
            item["notified"] = True
            storage.save_queue(q)


def _ikiz_idea(ch, meta, q, today, made):
    """Sıra ikizdeyse kaynak kanalın (channels.yaml ikiz: <kanal>) bu kanaldan iyi gitmiş videosunun çevirisi; yoksa/bozuksa None (kendi videosu)."""
    from . import ideas, ikiz
    if not ch.get("ikiz") or not ikiz.sirasi(made):
        return None
    primary = load_channels()[0]["id"]
    for _ in range(3):                                         # çevrilemeyen (kültüre özgü) video atlanır, sıradakine bakılır
        k = ikiz.sec(meta, q, today, ch["ikiz"], ch["id"], primary)
        if not k:
            print(f"ikiz: {ch['ikiz']} kanalında {ikiz.esik(meta, ch['id'], primary):.0f} izlenmeyi geçen yeni video yok, kanal kendi videosunu üretiyor")
            return None
        try:
            idea = ikiz.cevir(k, ideas._ask, ch.get("language", "tr"), mevcut=ikiz.basliklar(meta, q, ch["id"], primary))
        except Exception as e:
            print(f"ikiz atlandı ({type(e).__name__}: {str(e)[:160]})")
            return None
        if idea:
            print(f"ikiz video: {k['title']} -> {idea['title']}")
            return idea
        ikiz.kullanildi(meta, k["id"])
        storage.save_meta(meta)
    return None


def _voice():
    from . import tts
    return tts.LAST_VOICE[0]


def report():
    from . import analytics
    analytics.run(force=True)


def _queue_forwarded(q, v):
    """Bota iletilen videoyu (ör. beğenilen test videosu) başlığı ve açıklamasıyla onaylı olarak kuyruğa koy; publish yükler."""
    import re, tempfile
    if v.get("size", 0) > 20 * 1024 * 1024:
        notify.info("⚠️ Video 20 MB'tan büyük, Telegram botu indiremiyor. YouTube Studio'dan elle yüklemen gerekiyor.")
        return
    lines = [l.strip() for l in v["caption"].splitlines()]
    head = next((l for l in lines if l.startswith("[") and "]" in l), "")
    title = re.sub(r"^\[[^\]]*\]\s*", "", head).replace("🧪 TEST:", "").strip() or "Bunu biliyor muydun?"
    rest = [l for l in lines[lines.index(head) + 1:] if l] if head in lines else []
    tags = [w for l in rest for w in l.split() if w.startswith("#")]
    cap = " ".join(l for l in rest if not l.startswith("#"))
    ch = load_channels()[0]
    path = notify.download(v["file_id"], f"{tempfile.mkdtemp()}/iletilen.mp4")
    key = f"videos/{ch['id']}/{uuid.uuid4().hex}.mp4"
    storage.put_file(path, key)
    q.append(dict(id=uuid.uuid4().hex[:8], channel=ch["id"], day=dt.datetime.now(TR).date().isoformat() + "-elle", status="approved",
                  notified=True, title=title[:95], caption=cap, hashtags=tags[:10], claims=[], lang=ch.get("language", "tr"),
                  video_key=key, created=dt.datetime.now(TR).isoformat()))
    notify.info(f"📥 Video alındı, kanala yükleniyor: {title}")


def _record_score(meta, idea, day):
    """Her videonun öz denetim puanını sakla; sonraki video bu puanı geçmeye çalışır.
    Otomatik yayında onay olmadığı için 'iyi örnek' (best) son 10 videonun en yüksek puanlısından seçilir."""
    if not idea.get("score") or idea.get("fallback"):
        return
    sc = meta.setdefault("scores", [])
    idea["prev_score"] = sc[-1]["score"] if sc else None
    if idea.get("spec") and idea["score"] >= max([x["score"] for x in sc[-10:]] or [0]):
        meta["best"] = idea["spec"]
    sc.append({"day": day, "title": idea["title"][:60], "score": idea["score"], "weak": idea.get("weak", [])})
    meta["scores"] = sc[-30:]
    storage.save_meta(meta)


def preview():
    """Test: ilk kanal (ya da inputs.arg'daki kanal kimliği) için bir video üretir, kuyruğa koymadan yalnızca Telegram'a gönderir."""
    from . import ideas, video, analytics
    chs = load_channels()
    ch = next((c for c in chs if c["id"] == os.environ.get("OZET_ID")), chs[0])
    th = ch.get("themes") or []
    cin = bool((ch.get("belgesel") or {}).get("enabled"))          # 9 Ara: önizleme, yeni sinematik belgesel biçimini gösterir
    ideas.CINEMA[0] = cin
    if cin:
        os.environ["FABRIKA_THEME"] = BELGESEL_TEMA
    if th and not os.environ.get("FABRIKA_THEME"):                 # test: yarının temasını göster
        os.environ["FABRIKA_THEME"] = th[(dt.date.today().toordinal() + 1) % len(th)]
    meta = storage.load_meta()
    q = storage.load_queue()
    ideas.PERF[0] = analytics.learn_block(meta, ch["id"], chs[0]["id"])
    from . import outliers
    ideas.OUTLIER[0] = outliers.note(meta, ch.get("language", "tr"))
    ideas.GUNDEM[0] = [] if ch.get("editorial_cycle") else meta.get("gundem", [])      # üretimle aynı istem (24 Ara: iki deneme de gündem yüzünden aynı konuya gitti)
    if ch.get("editorial_cycle"):
        ideas.TARGET[0] = editorial_target(ch, [i for i in q if i["channel"] == ch["id"]])
    yon = os.path.join(os.path.dirname(__file__), "yonetmen.json")   # elle yazılmış senaryoyu denemek için: bu dosyayı dala ekle (ana dalda yok)
    if os.path.exists(yon):
        import json as _json
        from . import spec as specmod
        y = _json.load(open(yon, encoding="utf-8"))
        idea = dict(title=y["title"], caption=y.get("caption", ""), hashtags=y.get("hashtags", []), claims=y.get("claims", []),
                    spec=specmod.validate({"scenes": y["scenes"], "brand_id": y.get("brand_id", ideas.theme_of(ch)), "muzik": y.get("muzik")}))
        print("yönetmen senaryosu kullanılıyor:", y["title"])
    else:
        idea = ideas.make_idea(ch, history=[i["title"] for i in q if i["channel"] == ch["id"]][-50:],
                               notes=meta.get("notes", []), best=meta.get("best"), scores=meta.get("scores"))
    _belgesel(idea, cin)
    idea["notes"] = meta.get("notes", [])
    idea["retried"] = True                                         # önizleme: kalite kapısı durdurmasın, puanı başlıkta görelim
    clip = video.render(ch, idea)
    item = dict(id="test", channel=ch["id"], title="🧪 TEST: " + idea["title"], caption=idea["caption"],
                hashtags=idea["hashtags"], claims=idea.get("claims", []), fallback=idea.get("fallback", False),
                fixes=idea.get("fixes", []), score=idea.get("score"))
    try:
        _kart(clip, {**item, "spec": idea.get("spec")})             # 24 Ara: deneme videosu da kare kare incelenebilsin
    except Exception as e:
        print(f"inceleme kartı çıkarılamadı ({type(e).__name__}: {str(e)[:120]})")
    notify.send_for_review(item, clip, auto=True, label="🧪 Test videosu (yayınlanmayacak)")


def vitrin():
    """Elle yönetilen 'vitrin' videosu: fabrika/vitrin/ içindeki EN YENİ, henüz yapılmamış senaryoyu üretir.
    Öz puan >= 6 ise onaylı kuyruğa girer ve publish yükler; altındaysa onaya (Telegram) düşer."""
    import glob, json as _json, uuid as _uuid
    from . import ideas, video, spec as specmod
    ch = load_channels()[0]
    meta = storage.load_meta()
    done = set(meta.get("vitrin_done") or [])
    files = sorted(f for f in glob.glob(os.path.join(os.path.dirname(__file__), "vitrin", "*.json")) if os.path.basename(f) not in done)
    if not files:
        print("yapılacak vitrin senaryosu yok")
        return
    f = files[-1]
    y = _json.load(open(f, encoding="utf-8"))
    idea = dict(title=y["title"], caption=y.get("caption", ""), hashtags=y.get("hashtags", []), claims=y.get("claims", []),
                spec=specmod.validate({"scenes": y["scenes"], "brand_id": y.get("brand_id", ideas.theme_of(ch)), "muzik": y.get("muzik")}))
    idea["spec"]["lang"] = ch.get("language", "tr")
    if y.get("voice_style"):
        idea["spec"]["voice_style"] = y["voice_style"]
    idea["retried"] = True                                       # vitrin: yeni fikirle değiştirme, puanı yalnızca ölç
    print("vitrin senaryosu:", y["title"])
    clip = video.render(ch, idea)
    ok = (idea.get("score") or 0) >= 6 and (idea.get("kalite") or {}).get("gecti", True)   # vitrin vitrindir: teknik kalite kapısından da geçmeli
    key = f"videos/{ch['id']}/{_uuid.uuid4().hex}.mp4"
    storage.put_file(clip, key)
    today = dt.datetime.now(TR).date().isoformat()
    item = dict(id=_uuid.uuid4().hex[:8], channel=ch["id"], day=today + "-vitrin", status="approved" if ok else "pending",
                notified=False, title=idea["title"], caption=idea["caption"], hashtags=idea["hashtags"], claims=idea.get("claims", []),
                fallback=False, fixes=idea.get("fixes", []), spec=idea.get("spec"), lang=ch.get("language", "tr"),
                score=idea.get("score"), series=y.get("series"), vitrin=True, video_key=key, created=dt.datetime.now(TR).isoformat())
    q = storage.load_queue()
    q.append(item)
    storage.save_queue(q)
    meta = storage.load_meta()
    meta["vitrin_done"] = sorted(done | {os.path.basename(f)})
    storage.save_meta(meta)
    notify.send_for_review(item, clip, auto=ok, label=f"🎬 Vitrin videosu ({idea.get('score')}/10)" + ("" if ok else " — puan ya da kalite kontrolü yetersiz, onayını bekliyor"))
    item["notified"] = True
    storage.save_queue(q)
    if ok:
        publish()


def voice_test():
    """Seslendirme örneği: farklı seslerle aynı metni Telegram'a gönderir (hangisi daha iyi, dinleyip seç)."""
    from . import tts
    text = ("Venüs'te bir gün, bir yıldan daha uzun sürer. Gezegen kendi etrafında iki yüz kırk üç günde döner, "
            "ama Güneş'in etrafındaki turunu iki yüz yirmi beş günde tamamlar. Üstelik Güneş orada batıdan doğar!")
    voices = ["tr-TR-AhmetNeural"]
    if tts.GEMINI_KEY:
        voices = ["gemini:Charon", "gemini:Puck", "gemini:Fenrir", "gemini:Kore", "gemini:Orus"] + voices
    else:
        notify.info("ℹ️ GEMINI_API_KEY secret'ı yok, yalnızca ücretsiz Microsoft sesi denendi.")
    if os.environ.get("FABRIKA_ASR_ONLY"):
        voices = voices[:1]
    if os.environ.get("FABRIKA_TTS_COMPARE"):                   # yeni Gemini TTS modelini mevcutla karşılaştır
        voices = [f"gemini@{m}:{v}" for v in ("Charon", "Puck") for m in ("gemini-3.1-flash-tts-preview", "gemini-3.8-flash-tts")]
    for v in voices:
        try:
            sm = tts.sample(text, v)
            if os.environ.get("FABRIKA_ASR_ONLY"):
                print("ASR:", tts._whisper_words(sm))
                continue
            notify.audio(sm, f"🎙 Ses örneği: {v.replace('gemini@', '').replace('-flash-tts-preview', '').replace('-flash-tts', '')}")
        except Exception as e:
            notify.info(f"⚠️ {v} örneği üretilemedi: {type(e).__name__}")


REPO = os.environ.get("GITHUB_REPOSITORY", "srhtcnbz/fabrika-")
HELP = ("Fabrika komutları:\n/durum: eksik ayarlar, kuyruk, son hata\n/uret: şimdi 1 video üret (saat ve günlük kotayı beklemez)\n"
        "/rapor: kanal performans raporu\n/anahtarlar: hangi anahtar nereye girilir\n/youtube: YouTube bağlantısını yenile\n/notlar: geri bildirim notların\n/notsil: notları temizle\n"
        "Komut olmayan her mesajın kalıcı not olarak kaydedilir ve sonraki videolara uygulanır.\n/yardim: bu liste\n(Cloudflare Worker webhook'u komutu anında Actions'a iletir; Worker yoksa bot yalnızca zamanlayıcı çalışınca bakar, GitHub cron gecikebilir.)")
KEYS = [("CLAUDE_CODE_OAUTH_TOKEN", "Claude aboneliği: PC'de `claude setup-token`"),
        ("TG_TOKEN", "Telegram bot (BotFather)"), ("TG_CHAT_ID", "Telegram sohbet numaran"),
        ("YT_CLIENT_ID", "Google Cloud OAuth (TV türü)"), ("YT_CLIENT_SECRET", "Google Cloud OAuth (TV türü)"),
        ("YT_REFRESH_DEMIRYOLU_YT", "youtube-auth iş akışı Telegram'a gönderir"),
        ("GEMINI_API_KEY", "Gemini seslendirme (aistudio.google.com/apikey, ücretsiz)"),
        ("FAL_KEY", "yalnızca engine: ai için (isteğe bağlı)")]


def _set(k):
    return bool(os.environ.get(k) or (k == "TG_CHAT_ID" and notify.chat()))


def _status_text(q, meta):
    lines = ["📋 Fabrika durumu"]
    have = [k for k, _ in KEYS if _set(k)]
    miss = [k for k, _ in KEYS if not _set(k) and k != "FAL_KEY"]
    lines.append(f"Anahtarlar: {len(have)} tamam" + (f", eksik: {', '.join(miss)}" if miss else " ✅"))
    for st, label in (("pending", "onay bekleyen"), ("approved", "yayın bekleyen"), ("published", "yayınlanan")):
        lines.append(f"{label}: {sum(1 for i in q if i['status'] == st)}")
    last = [i for i in q if i.get("created")][-1:] 
    if last:
        lines.append(f"son video: {last[0]['title']} ({last[0]['status']})")
    if meta.get("last_error"):
        lines.append(f"son hata: {meta['last_error']}")
    return "\n".join(lines)


def review():
    """Telegram'dan gelen onay/red cevaplarını ve komutları işle."""
    q = storage.load_queue()
    decisions, cmds, texts = notify.poll()
    meta0 = storage.load_meta()
    if not meta0.get("commands_v5"):                      # Telegram'da "/" menüsünü bir kez kur
        notify.set_commands([("durum", "Eksik ayarlar, kuyruk, son hata"), ("uret", "Şimdi 1 video üret"), ("rapor", "Kanal performans raporu"),
                             ("anahtarlar", "Anahtarlar nereye girilir"), ("youtube", "YouTube bağlantısını yenile"), ("notlar", "Geri bildirim notlarım"), ("notsil", "Notları temizle"), ("yardim", "Komut listesi")])
        meta0["commands_v5"] = True
        storage.save_meta(meta0)
    meta = storage.load_meta()
    for item_id, decision in decisions:
        for it in q:
            if it["id"] == item_id and it["status"] == "pending":
                it["status"] = "approved" if decision == "ok" else "rejected"
                if it["status"] == "rejected":
                    storage.delete_file(it["video_key"])
                    it.pop("spec", None)
                    meta["await_note"] = it["title"]
                    notify.info(f"❌ Reddedildi: {it['title']}\nNeyi beğenmedin? Kısaca yaz (ör. 'yazılar çok küçük', 'daha çok hareket'). "
                                "Sonraki tüm videolar bu notlara göre üretilir.")
                else:
                    if it.get("spec"):
                        meta["best"] = it["spec"]                  # son onaylanan = Claude'a iyi örnek
                    notify.info(f"✅ Onaylandı: {it['title']}\nYouTube'a yükleniyor.")
    for v in notify.VIDEOS:                                      # bota iletilen video = "bunu kanala yükle"
        _queue_forwarded(q, v)
    for t in list(texts):                                        # YouTube bağlantı akışı: yapıştırılan 127.0.0.1 adresi not değil, yetki kodudur
        from . import yt_auth
        code = yt_auth.code_from(t) if ("code=" in t or t.startswith("4/")) else None
        if code:
            texts.remove(t)
            if meta.get("yt_code_used") == code[-16:]:               # youtube-auth beklerken zaten işledi
                continue
            import subprocess
            acct = (meta.get("yt_auth_wait") or {}).get("account", "demiryolu_yt")
            r = subprocess.run(["gh", "workflow", "run", "youtube-auth.yml", "-R", REPO, "-f", f"account={acct}", "-f", f"code={code}"],
                               capture_output=True, text=True)
            notify.info("🔑 Kod alındı, bağlantı tamamlanıyor (1-2 dk)." if r.returncode == 0 else "❌ Yetki tamamlanamadı: " + (r.stderr or "")[:200])
    for t in texts:                                              # komut olmayan her mesaj = kalıcı geri bildirim notu
        note = t.strip()[:300]
        if meta.get("await_note"):
            note = f"('{meta.pop('await_note')[:50]}' reddedildi) {note}"
        meta.setdefault("notes", []).append(note)
        meta["notes"] = meta["notes"][-20:]
        notify.info("📝 Not alındı, sonraki videolarda uygulanacak. /notlar ile gör, /notsil ile temizle.")
    for it in q:                                                 # kuyruğu şişirme: işi biten videonun tarifi silinir
        if it["status"] in ("published", "rejected"):
            it.pop("spec", None)
    storage.save_queue(q)
    storage.save_meta(meta)
    meta = storage.load_meta()
    for acct, day in (meta.get("yt_auth") or {}).items():          # Testing modunda Google yetkiyi 7 günde düşürür
        age = (dt.date.today() - dt.date.fromisoformat(day)).days
        if age >= 6 and meta.get("yt_remind") != day:
            notify.info("⏰ YouTube bağlantısı yarın-bugün düşecek (Google test modu 7 gün). Yenilemek için /youtube yaz, "
                        "gelen bağlantıda izin ver; gerisi otomatik.")
            meta["yt_remind"] = day
            storage.save_meta(meta)
    if dt.datetime.now(TR).hour >= 12:                            # günde bir kez kanal raporu + öğrenme verisi
        try:
            from . import analytics
            analytics.run()
        except Exception as e:
            print(f"analiz atlandı ({type(e).__name__}: {str(e)[:160]})")
    if not cmds:
        return
    for c in dict.fromkeys(cmds):
        print("telegram komut:", "uret" if c == "üret" else c, flush=True)
        if c in ("durum", "status"):
            notify.info(_status_text(q, meta))
        elif c in ("uret", "üret"):
            meta["force_generate"] = True
            storage.save_meta(meta)
            if not notify.info("🛠 Tamam, birkaç dakika içinde 1 video üretiyorum."):
                print("telegram: /uret onay mesajı gönderilemedi (force_generate yine de kaydedildi)", flush=True)
        elif c in ("rapor", "report"):
            try:
                from . import analytics
                analytics.run(force=True)
            except Exception as e:
                notify.info(f"⚠️ Rapor alınamadı: {type(e).__name__}")
        elif c in ("notlar", "notes"):
            ns = meta.get("notes", [])
            notify.info("📝 Kayıtlı notlar:\n" + ("\n".join(f"{k + 1}. {x}" for k, x in enumerate(ns)) or "(henüz not yok)"))
        elif c in ("notsil",):
            meta["notes"] = []
            storage.save_meta(meta)
            notify.info("🗑 Notlar temizlendi.")
        elif c in ("youtube", "yt"):
            import subprocess
            r = subprocess.run(["gh", "workflow", "run", "youtube-auth.yml", "-R", REPO, "-f", "account=demiryolu_yt"],
                               capture_output=True, text=True)
            notify.info("🔑 YouTube yetkisi başlatıldı, 1-2 dk içinde bağlantı ve kod gelecek." if r.returncode == 0
                        else "❌ YouTube yetkisi başlatılamadı: " + (r.stderr or "")[:200])
        elif c in ("anahtarlar", "ayarlar"):
            url = f"https://github.com/{REPO}/settings/secrets/actions"
            notify.info("🔑 Anahtarlar GitHub'da şifreli saklanır. Buradan gir (New repository secret → ad + değer):\n"
                        + url + "\n\n" + "\n".join(f"{'✅' if _set(k) else '⬜'} {k}: {d}" for k, d in KEYS))
        else:
            notify.info(HELP)


PENDING_DAYS = 3


def _expire_pending(q):
    """Onay bekleyen video 3 günden eskiyse reddedilir ve depodan silinir (eski videolar birikmesin; repo public)."""
    today = dt.datetime.now(TR).date()
    n = 0
    for it in q:
        if it.get("status") != "pending" or it.get("id") == "test":
            continue
        try:
            day = dt.date.fromisoformat(str(it.get("day", ""))[:10])
        except ValueError:
            continue
        if (today - day).days > PENDING_DAYS:
            if it.get("video_key"):
                storage.delete_file(it["video_key"])
            it["status"] = "rejected"
            it["note"] = f"{PENDING_DAYS} günden uzun onay bekledi, otomatik silindi"
            it.pop("spec", None)
            n += 1
    if n:
        storage.save_queue(q)
        print(f"{n} eski bekleyen video silindi")
    return n


def mascot_off(ch, n, today):
    """Maskot A/B testi (30 Kas, Serhat onayladı): mascot_test_until tarihine kadar (dahil) videolar sırayla maskotlu / maskotsuz çıkar.
    n = kanalın kuyruktaki video sayısı (her videoda 1 artar). Aynı gün, aynı saatler: fark maskottan gelir."""
    until = str(ch.get("mascot_test_until", ""))
    return bool(until) and str(today) <= until and n % 2 == 1


def _fg(p):
    """perf_table 'gerçek' sütunu: render edilen videoda gerçek çekim sahnesi / toplam sahne (analytics.footage); veri yoksa boş."""
    return f"{p['real']}/{p['shots']}" if p.get("real") is not None else ""


def perf_table():
    """Tanı (yan etkisiz): günlük analizde toplanan izleyici verisini kuyruk kayıtlarıyla (seri, öz puan, yayın saati) birleştirip günlüğe yaz.
    Hangi seri/başlık kalıbı tutuyor, hiç dağıtılmayan videoların ortak yanı ne sorularına bakmak için (6 Ara)."""
    meta, q = storage.load_meta(), storage.load_queue()
    by = {it["results"]["youtube"]: it for it in q if isinstance(it.get("results"), dict) and it["results"].get("youtube")}
    print("PERF|id|yayın(TR)|yaş_s|izlenme|ort%|ort_sn|takılan%|süre|öz_puan|seri|kalıp|başlık|açılış|gerçek")
    for vid, p in sorted((meta.get("perf") or {}).items(), key=lambda kv: kv[1].get("age_h", 0)):
        it = by.get(vid, {})
        print("PERF|" + "|".join(str(x) for x in (
            vid, str(it.get("published_at", ""))[:16], round(p.get("age_h", 0)), p.get("views", ""), p.get("avg_pct", ""), p.get("avg_sec", ""),
            p.get("engaged_pct", ""), p.get("dur", ""), it.get("score", ""), it.get("series", "") + (" [belgesel]" if it.get("belgesel") or (it.get("spec") or {}).get("brand_id") == BELGESEL_TEMA else ""), p.get("format", ""), p.get("title", ""), it.get("acilis") or "", _fg(p))))
    hist = meta.get("subs_hist") or {}
    print("PERF_SON abone:", hist[max(hist)] if hist else None, "| perf_at:", meta.get("perf_at"))   # 14 Ara: meta["subs"] diye alan yok, hep None yazıyordu
    from . import analytics
    print("PERF_OZET", analytics.distribution_line(meta.get("perf")))
    for line in filter(None, analytics.breakdown_lines(meta.get("perf")) + [analytics.pace_line(hist)]):     # 16 Ara: biçim, yayın saati, abone hızı
        print("PERF_KIYAS", line)
    for line in analytics.tech_lines(meta.get("perf")):                                                      # 21 Ara: ölü videoların YouTube tarafındaki teknik durumu
        print("PERF_TEKNIK", line)
    print("PERF_YPP", analytics.ypp_line(hist[max(hist)] if hist else None, meta.get("ypp")) or "veri yok (günlük rapor henüz 90 günlük izlenmeyi toplamadı)")   # 25 Ara
    for cid, o in sorted((meta.get("perf_other") or {}).items()):                                            # 20 Ara: öteki kanallar (PromptLab Facts)
        print("PERF_DIGER|kanal|id|yayın(TR)|yaş_s|izlenme|ort%|takılan%|öz_puan|kalıp|başlık|gerçek")
        for vid, p in sorted((o.get("perf") or {}).items(), key=lambda kv: kv[1].get("age_h", 0)):
            it = by.get(vid, {})
            print("PERF_DIGER|" + "|".join(str(x) for x in (cid, vid, str(it.get("published_at", ""))[:16], round(p.get("age_h", 0)), p.get("views", ""),
                                                           p.get("avg_pct", ""), p.get("engaged_pct", ""), it.get("score", ""), p.get("format", ""), p.get("title", ""), _fg(p))))
        print("PERF_DIGER_OZET", cid, "| abone:", o.get("subs"), "| veri:", o.get("at"), "|", analytics.distribution_line(o.get("perf")))
        for line in analytics.breakdown_lines(o.get("perf")):
            print("PERF_DIGER_KIYAS", cid, line)
        for line in analytics.tech_lines(o.get("perf")):
            print("PERF_DIGER_TEKNIK", cid, line)
        print("PERF_DIGER_YPP", cid, analytics.ypp_line(o.get("subs"), o.get("ypp")) or "veri yok")
    print("KUYRUK|gün|durum|öz_puan|düşük|seri|kalıp|haber|başlık")
    for it in q[-14:]:
        print("KUYRUK|" + "|".join(str(x) for x in (it.get("day"), it.get("status"), it.get("score"), it.get("low", ""), it.get("series"), it.get("format"),
                                                    (it.get("haber") or {}).get("url", ""), it.get("title"))))


LOW_EXTRA = 2          # günde en fazla bu kadar düşük puanlı video kotadan düşülmez (Claude kotası ve süre sınırı)


BELGESEL_TEMA = "tema_belgesel"


def belgesel_due(ch, made, haber=None, fragman=None):
    """9 Ara (Serhat: "daha sinematik, belgesel film gibi"): günün belirli sıradaki videoları (belgesel.slots, 0 tabanlı) sinematik belgesel.
    Haber ve fragman videoları kendi biçiminde kalır. Aynı gün, aynı saatler: izlenme farkı tarzdan gelir (perf_table'da 'belgesel' sütunu)."""
    b = ch.get("belgesel") or {}
    slots = b.get("slots") or []
    return bool(b.get("enabled")) and not haber and not fragman and (slots == "all" or made in slots)


def _belgesel(idea, cin):
    if cin and isinstance(idea.get("spec"), dict):
        idea["spec"]["voice_style"] = "belgesel"
        idea["belgesel"] = True


def made_today(q, ch, today):
    """Bugünkü üretim sayısı. Öz denetimden geçemeyip yayınlanmayan videolar (low) en fazla LOW_EXTRA kadar sayılmaz:
    4 Ara'da 5 denemenin 2'si 4/10 aldı ve gün 3 videoyla kapandı; hedef günde 5 YAYINLANAN video."""
    mine = [i for i in q if i["channel"] == ch["id"] and i.get("day") == today]
    low = sum(1 for i in mine if i.get("low") and i.get("status") != "published")
    return len(mine) - min(low, LOW_EXTRA)


def slot_open(ch, q, it, now=None):
    """publish_slots ("HH:MM" listesi, TR saati) tanımlıysa: bugün yayınlanan video sayısı, saati gelmiş slot sayısından azsa yayınla.
    slots_from (YYYY-MM-DD) öncesinde ve slot tanımlı değilse eski davranış: hemen yayınla. Vitrin videosu slot beklemez."""
    slots = ch.get("publish_slots") or []
    now = now or dt.datetime.now(TR)
    if not slots or it.get("vitrin") or now.date().isoformat() < str(ch.get("slots_from", "")):
        return True
    hm = now.strftime("%H:%M")
    due = sum(1 for x in slots if str(x) <= hm)
    today = now.date().isoformat()
    done = sum(1 for o in q if o.get("channel") == ch["id"] and not o.get("vitrin") and o is not it
               and str(o.get("published_at", ""))[:10] == today)
    return done < due


def yapilan_basliklar(q, kanal):
    """Tekrarı önlenecek başlıklar. 25 Ara: düşük puanla yayınlanmayan konu bir kez daha denenebilir; "İnsanlar yok olsa metroya ne olur?" yarışı
    88 ile kazandı ama görsel kotası bittiği için kötü görsellerle 4 aldı. İkinci kez de düşük kalırsa konu kapanır."""
    b = [i for i in q if i["channel"] == kanal]
    dusuk = [i["title"] for i in b if i.get("low") and i.get("status") != "published"]
    return [i["title"] for i in b if not (i["title"] in dusuk and dusuk.count(i["title"]) == 1 and i.get("low"))]


def yayin_sirasi(q):
    """25 Ara: önce güncel yöntemle üretilenler (analytics.NESIL), eskiler yedek. İngilizce kanalda eski yöntemin 1/8 ve 2/7 gerçek çekimli
    videoları sırada bekliyordu; günde 2 üretilip 2 yayınlandığı için yeni videolar hep 2 gün geç çıkardı."""
    from . import analytics
    return sorted(q, key=lambda it: it.get("nesil") != analytics.NESIL and not it.get("vitrin"))


def publish():
    """Onaylı ve saati gelmiş videoları yayınla. Platform başına ilerler; kimlik bilgisi eksik platform atlanır.
    En az bir platformda yayınlandıysa ve kalanların kimlik bilgisi hiç yoksa video 'published' olur ve depodan silinir
    (eskiden TikTok anahtarı olmadığı için YouTube'daki videolar depoda birikiyordu). Hata diğer platformu durdurmaz."""
    q = storage.load_queue()
    chans = {c["id"]: c for c in load_channels()}
    hour = dt.datetime.now(TR).hour
    _expire_pending(q)
    for it in q:                                            # alt sınır sonradan düşürüldüyse bekleyen ama artık geçen videoları yayına al
        if it.get("vitrin"):  # Vitrin kendi puan ve teknik kalite kontrolünden geçer. Bekliyorsa elle onay gerekir.
            continue
        c = chans.get(it["channel"]) or {}
        if (it.get("status") == "pending" and c.get("auto_publish") and not it.get("fallback") and it.get("id") != "test"
                and it.get("score") is not None and it["score"] >= c.get("min_score", 0)):
            it["status"] = "approved"
            print(f"alt sınırı geçiyor, yayına alındı: {it['title'][:50]} ({it['score']}/10)")
    plats = (("youtube", publish_yt, "YT_REFRESH_"), ("tiktok", publish_tt, "TT_REFRESH_"))
    for it in yayin_sirasi(q):
        ch = chans[it["channel"]]
        ph = ch.get("publish_hours") or []                # boş liste = onaylanınca hemen yayınla
        if it["status"] != "approved" or (ph and hour < min(ph)):
            continue
        if not slot_open(ch, q, it):                       # yayın saatleri: günün videoları güne yayılır
            continue
        results = it.setdefault("results", {})
        path, skipped = None, []
        for name, mod, prefix in plats:
            if name not in ch["platforms"] or name in results:
                continue
            acct = ch["platforms"][name]["account"]
            has = os.environ.get(prefix + acct.upper())
            if not has and name == "youtube":                  # yetki bağlantı akışıyla alınan token şifreli depoda (secret gerekmez: PromptLab Facts)
                from . import yt_creds
                has = yt_creds.token(acct)
            if not has:
                skipped.append(f"{name} ({prefix}{acct.upper()})")
                continue
            try:
                path = path or storage.get_file(it["video_key"])
                results[name] = mod.upload(acct, path, it)
                it.setdefault("published_at", dt.datetime.now(TR).isoformat())
                (notify.digest if notify.QUIET else notify.info)(f"✅ Yayınlandı [{name}]: {it['title'][:60]} -> {results[name]}")
            except Exception as e:
                notify.info(f"⚠️ {name} yüklemesi başarısız ({it['title']}): {type(e).__name__}")
                print(f"{name} hata: {e!r}")
        if skipped and not it.get("skip_notified"):
            notify.info(f"ℹ️ '{it['title']}' onaylandı ama şu platformlar için kimlik bilgisi eksik, atlandı: "
                        + ", ".join(skipped))
            it["skip_notified"] = True
        nocred = {x.split(" ")[0] for x in skipped}           # kimlik bilgisi hiç olmayan platform yayını bekletmesin
        if results and all(n in results or n in nocred for n, _, _ in plats if n in ch["platforms"]):
            it["status"] = "published"                     # (repo public: yayınlanan videonun kopyası depoda kalmasın)
            storage.delete_file(it["video_key"])          # depolamayı şişirme
        storage.save_queue(q)
    storage.save_queue(q)


def _uzun():
    """Uzun video testi (yatay 8-10 dk): Telegram'a önizleme, kanala yüklemez. Ayrıntı: fabrika/uzun.py"""
    from . import uzun
    uzun.run()


def ozet():
    """İnceleme kartı (10 Ara): son kuyruk videosundan 16 kare + ses spektrogramı + sahne listesi, tek görsel. 'logs' release'ine
    ozet.jpg olarak yüklenir (şifresiz: yalnız yayına hazırlanan videonun kareleri). Videolar şifreli olduğu için dışarıdan izlenemiyordu."""
    q = [it for it in storage.load_queue() if it.get("video_key")]
    want = os.environ.get("OZET_ID", "")
    it = next((x for x in q if x["id"] == want), None) if want else max(q, key=lambda x: x.get("created", ""))
    _kart(storage.get_file(it["video_key"]), it)


def _kart(src, it):
    """src videosunun inceleme kartını çıkarıp 'logs' release'ine yükler (ozet ve preview kullanır)."""
    import re, subprocess, subprocess as _sp, tempfile as _tf, wave as _wave
    import numpy as np
    from PIL import Image, ImageDraw
    from .publish_yt import _ffmpeg
    d = _tf.mkdtemp()
    ff = _ffmpeg()
    dur = float(re.search(r"Duration: (\d+):(\d+):([\d.]+)", _sp.run([ff, "-i", src], capture_output=True, text=True).stderr).groups()[2]) + 0.0
    tiles = []
    for k in range(16):
        t = 0.15 + k * (dur - 0.3) / 15
        p = f"{d}/f{k}.jpg"
        _sp.run([ff, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=270:480", p], check=True)
        im = Image.open(p).convert("RGB"); ImageDraw.Draw(im).text((6, 6), f"{t:.1f}s", fill=(255, 230, 0)); tiles.append(im)
    _sp.run([ff, "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", "8000", f"{d}/a.wav"], check=True)
    w = _wave.open(f"{d}/a.wav"); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32767
    W_ = 270 * 8
    spec = Image.new("RGB", (W_, 300), (10, 10, 10)); dr = ImageDraw.Draw(spec)
    hop = max(1, len(x) // W_)
    for c in range(W_):
        seg = x[c * hop:(c + 1) * hop]
        if len(seg) < 64:
            continue
        mag = np.abs(np.fft.rfft(seg[:256] * np.hanning(min(256, len(seg[:256])))))[:128]
        for r, v in enumerate(mag):
            g = int(min(255, 40 * np.log1p(v * 20)))
            dr.point((c, 299 - r * 2), fill=(g, g // 2, 255 - g)); dr.point((c, 298 - r * 2), fill=(g, g // 2, 255 - g))
    tc = 0.0
    for sc in (it.get("spec") or {}).get("scenes", [])[:-1]:
        tc += float(sc.get("dur", 0)); dr.line([(tc / dur * W_, 0), (tc / dur * W_, 299)], fill=(255, 0, 0))
    sheet = Image.new("RGB", (W_, 960 + 300), (0, 0, 0))
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % 8) * 270, (k // 8) * 480))
    sheet.paste(spec, (0, 960))
    out = os.path.abspath("ozet.jpg"); sheet.save(out, quality=82)
    subprocess.run(["gh", "release", "upload", "logs", out, "-R", os.environ.get("GITHUB_REPOSITORY", ""), "--clobber"], check=False)
    print("ÖZET", it["id"], it.get("status"), it.get("title"), f"{dur:.1f} sn", "puan", it.get("score"))
    for i, sc in enumerate((it.get("spec") or {}).get("scenes", [])):
        print("SAHNE", i, sc.get("type"), sc.get("dur"), sc.get("stock"), "gecmis" if sc.get("gecmis") else "", "|", sc.get("say") or sc.get("lines") or sc.get("text"))


def _outliers():
    from . import outliers, ideas
    outliers.run(ask=ideas._ask, notify_fn=notify.info, force=True)


def stok_ara():
    """Elle stok seçimi için aday kartı (10 Ara): STOK_Q='sorgu1;sorgu2;...' -> her sorgu için fabrikanın aday kareleri, Pexels kimlikleriyle.
    'logs' release'ine stok_ara.jpg yüklenir; seçilen kimlik vitrinde "stock": "pexels:<id>" olarak yazılır."""
    import subprocess, tempfile as _tf, requests as _rq
    from PIL import Image, ImageDraw, ImageOps
    from . import stock
    qs = [q.strip() for q in os.environ.get("STOK_Q", "").split(";") if q.strip()]
    rows, d = [], _tf.mkdtemp()
    for qi, q in enumerate(qs):
        vids = [v for v, _ in stock.search(q, 5)]          # fabrikanın gördüğü adayların aynısı: önce dikey, sonra ortadan kırpılan yatay
        row = []
        for k, v in enumerate(vids):
            p = f"{d}/{qi}_{k}.jpg"
            open(p, "wb").write(_rq.get(stock._thumb_url(v), timeout=60).content)
            im = ImageOps.fit(Image.open(p).convert("RGB"), (240, 427))
            ImageDraw.Draw(im).rectangle([0, 0, 240, 26], fill=(0, 0, 0)); ImageDraw.Draw(im).text((4, 6), f"{qi + 1}-{k + 1} {v['id']} {int(v.get('duration', 0))}s", fill=(255, 230, 0))
            row.append(im)
            print("STOK", qi + 1, k + 1, v["id"], v.get("duration"), q, (v.get("url") or "")[-70:])
        rows.append(row)
    sheet = Image.new("RGB", (240 * max([1] + [len(r_) for r_ in rows]), 427 * max(1, len(rows))), (0, 0, 0))
    for r_, row in enumerate(rows):
        for c, im in enumerate(row):
            sheet.paste(im, (c * 240, r_ * 427))
    out = os.path.abspath("stok_ara.jpg"); sheet.save(out, quality=80)
    subprocess.run(["gh", "release", "upload", "logs", out, "-R", os.environ.get("GITHUB_REPOSITORY", ""), "--clobber"], check=False)


if __name__ == "__main__":
    {"generate": generate, "review": review, "publish": publish, "preflight": preflight, "preview": preview, "vitrin": vitrin, "voice": voice_test, "report": report, "uzun": _uzun, "perf_table": perf_table, "ozet": ozet, "stok_ara": stok_ara, "outliers": _outliers}[sys.argv[1]]()