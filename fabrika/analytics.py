"""Kanal performansı: YouTube'dan her videonun izlenme/beğeni/yorum sayısını (Data API) ve varsa izlenme oranlarını
(Analytics API) çeker, meta["perf"]'e yazar, Telegram'a günlük rapor gönderir ve fikir istemine "ne tuttu, ne tutmadı"
bloğunu hazırlar. Amaç: Claude'un öz puanı değil, gerçek izleyici davranışı.

Analytics API (izlenip geçilmeme, izleme yüzdesi) için YouTube yetkisinde yt-analytics.readonly izni gerekir;
yoksa yalnızca Data API sayılarıyla çalışır."""
import datetime as dt
import os
from . import notify, storage

SCOPES_NOTE = "yt-analytics.readonly"


def _creds(account):
    from google.oauth2.credentials import Credentials
    return Credentials(None, refresh_token=__import__("fabrika.yt_creds", fromlist=["x"]).token(account),
                       client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                       token_uri="https://oauth2.googleapis.com/token")


def _age_h(pub):
    t = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
    return max(1.0, (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 3600)


def _tr_hour(pub):
    """YouTube yayın anının Türkiye saatiyle saati (yayın slotu karşılaştırması için)."""
    return (dt.datetime.fromisoformat(pub.replace("Z", "+00:00")) + dt.timedelta(hours=3)).hour


def _iso_sec(d):
    """YouTube süre biçimi (ISO 8601, ör. PT29S, PT1M2S) -> saniye; okunamazsa None."""
    import re
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", d or "")
    if not m or not any(m.groups()):
        return None
    dd, h, mi, sec = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + sec


def tech(v):
    """21 Ara: bir videonun YouTube tarafındaki teknik durumu (videos.list status + contentDetails). Dönen: (süre sn, işaretler).
    İşaret = dağıtımı kesebilecek, YouTube'un kendi bildirdiği durum: yükleme işlenmedi/reddedildi, herkese açık değil, çocuklara özel,
    bölge engeli (telif talebi böyle görünür), yaş kısıtı, SD çözünürlük. Temiz videoda işaret listesi boştur."""
    st, cd = v.get("status") or {}, v.get("contentDetails") or {}
    flags = []
    up = st.get("uploadStatus")
    if up and up != "processed":
        flags.append("yükleme: " + up + (f" ({st.get('rejectionReason') or st.get('failureReason')})" if st.get("rejectionReason") or st.get("failureReason") else ""))
    if st.get("privacyStatus") and st["privacyStatus"] != "public":
        flags.append("gizlilik: " + st["privacyStatus"])
    if st.get("madeForKids"):
        flags.append("çocuklara özel")
    rr = cd.get("regionRestriction") or {}
    if rr.get("blocked"):
        flags.append(f"{len(rr['blocked'])} ülkede engelli")
    if "allowed" in rr:
        flags.append(f"yalnız {len(rr['allowed'])} ülkede açık")
    if (cd.get("contentRating") or {}).get("ytRating"):
        flags.append("yaş kısıtı")
    if cd.get("definition") == "sd":
        flags.append("SD çözünürlük")
    return _iso_sec(cd.get("duration")), flags


def tech_lines(perf):
    """Ölü videoların (48 saat+, 50 izlenme altı) teknik durumu dağıtılanlardan farklı mı? İlk satır özet; sonrakiler işaretli videolar (her yaştan).
    Yalnız ölçer. Süre verisi olmayan (bu ölçümden önce toplanmış) kayıtlar sayılmaz."""
    ps = [p for p in (perf or {}).values() if p.get("dur") is not None]
    if not ps:
        return []
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    old = [p for p in ps if p.get("age_h", 0) >= MATURE_H and p.get("source", "fabrika") == "fabrika"]
    dead, live = [p for p in old if p.get("views", 0) < DEAD_VIEWS], [p for p in old if p.get("views", 0) >= DEAD_VIEWS]
    flagged = [p for p in ps if p.get("tech")]
    head = (f"🔧 Teknik durum: ölü {len(dead)} videonun {sum(1 for p in dead if p.get('tech'))} tanesinde, dağıtılan {len(live)} videonun "
            f"{sum(1 for p in live if p.get('tech'))} tanesinde YouTube işareti var")
    if dead and live:
        head += f"; süre medyanı ölü {med([p['dur'] for p in dead])} sn / dağıtılan {med([p['dur'] for p in live])} sn"
    return [head] + [f"   • {p.get('views', 0)} izl. ({p.get('age_h', 0)} sa) {', '.join(p['tech'])} - {p.get('title', '')[:45]}"
                     for p in sorted(flagged, key=lambda p: p.get("age_h", 0))[:8]]


def _is_belgesel(it):
    return bool(it.get("belgesel") or it.get("theme") == "tema_belgesel" or (it.get("spec") or {}).get("brand_id") == "tema_belgesel")


def footage(it):
    """22 Ara: videonun render edilen hâlinde (öz denetimden SONRA) kaç sahne gerçek hareketli çekim?
    Dönen: (gerçek çekim sahnesi, toplam hook/illus/outro sahnesi) ya da bilinmiyorsa None. Gerçek çekim = sahnede "frames" var
    (stock.resolve doldurur; öz denetim "stock"u silerse kareler de gider). Kuyruk kaydı üretim anında "real"/"shots" taşır
    (main.generate): yayınlanan videonun spec'i kuyruktan silindiği için sonradan sayılamaz."""
    it = it or {}
    if it.get("real") is not None and it.get("shots"):
        return int(it["real"]), int(it["shots"])
    scenes = [sc for sc in (it.get("spec") or {}).get("scenes") or [] if isinstance(sc, dict) and sc.get("type") in ("hook", "illus", "outro")]
    if not scenes:
        return None
    return sum(1 for sc in scenes if sc.get("frames")), len(scenes)


PRUNE = dict(days=7, min_views=300, max_per_run=3)


def prune(yt, items, cfg=None, now=None):
    """Yüklendikten `days` gün sonra `min_views` altında kalan herkese açık videoyu GİZLİ yapar (silmez).
    Çalışma başına en fazla `max_per_run`. Gizlenenler meta["gizlenen"]'e yazılır, Telegram'a bildirilir. Dönen: gizlenen id'ler."""
    try:
        import yaml
        cfg = cfg or {**PRUNE, **(yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][0].get("prune") or {})}
    except Exception:
        cfg = cfg or PRUNE
    if cfg.get("enabled") is False:
        return []
    out = []
    for v in sorted(items, key=lambda v: v["snippet"]["publishedAt"]):
        if len(out) >= cfg["max_per_run"]:
            break
        if (v.get("status") or {}).get("privacyStatus") != "public":
            continue
        age_d = _age_h(v["snippet"]["publishedAt"]) / 24
        views = int((v.get("statistics") or {}).get("viewCount", 0))
        if age_d >= cfg["days"] and views < cfg["min_views"]:
            st = dict(v["status"]); st["privacyStatus"] = "private"
            yt.videos().update(part="status", body={"id": v["id"], "status": st}).execute()
            out.append((v["id"], v["snippet"]["title"][:60], views))
    if out:
        meta = storage.load_meta()
        meta["gizlenen"] = (meta.get("gizlenen") or []) + [{"id": i, "title": t, "views": n, "day": dt.date.today().isoformat()} for i, t, n in out]
        storage.save_meta(meta)
        notify.info("🙈 Zayıf videolar gizlendi (silinmedi, YouTube Studio'dan geri açılabilir):\n"
                    + "\n".join(f"• {t} ({n} izlenme)" for _, t, n in out))
    return [i for i, _, _ in out]


def collect(account="demiryolu_yt", channel=None):
    """channel verilirse (ana kanal dışındaki kanal, ör. promptlab_en) yalnız ölçer: kuyruktan o kanalın videoları eşlenir,
    gizleme (prune) ve seri taraması YAPILMAZ (ikisi de ana kanalın ayarlarını ve Türkçe seri listesini kullanır)."""
    from googleapiclient.discovery import build
    q = storage.load_queue()
    vids = {it["results"]["youtube"]: it for it in q if isinstance(it.get("results"), dict) and it["results"].get("youtube")
            and (channel is None or it.get("channel") == channel)}
    creds = _creds(account)
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    # Kanaldaki TÜM videolar (Fabrika + diğer sistem): öğrenme ve konu tekrarını önleme ikisini de kapsasın
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    allv = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50).execute().get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in allv] or list(vids)[-50:]
    if not ids:
        return None
    perf = {}
    r = yt.videos().list(part="statistics,snippet,status,contentDetails", id=",".join(ids)).execute()   # 21 Ara: contentDetails (süre, bölge engeli); videos.list parça sayısından bağımsız 1 birim
    for v in r.get("items", []):
        st, it = v.get("statistics", {}), vids.get(v["id"], {"source": "diğer"})
        age = _age_h(v["snippet"]["publishedAt"])
        views = int(st.get("viewCount", 0))
        perf[v["id"]] = {"title": v["snippet"]["title"].replace(" #Shorts", "")[:70], "views": views,
                         "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0)),
                         "age_h": round(age), "per_day": round(views / max(1, age / 24), 1),
                         "theme": it.get("theme"), "voice": it.get("voice"), "format": it.get("format"),
                         "series": it.get("series"), "fragman": it.get("fragman"), "ritim": it.get("ritim"), "source": it.get("source", "fabrika"),
                         "belgesel": _is_belgesel(it), "pub_h": _tr_hour(v["snippet"]["publishedAt"]), "acilis": it.get("acilis"),
                         "nesil": it.get("nesil"), "hook_real": it.get("hook_real")}
        fg = footage(it)
        if fg:
            perf[v["id"]]["real"], perf[v["id"]]["shots"] = fg
        dur, flags = tech(v)
        if dur is not None:
            perf[v["id"]]["dur"] = dur
        if flags:
            perf[v["id"]]["tech"] = flags
    try:                                                   # zayıf videoları gizle (silme YOK: geri alınabilir; Serhat onayı 28 Kas)
        hidden = prune(yt, r.get("items", [])) if channel is None else []
        for vid in hidden:
            perf.pop(vid, None)
    except Exception as e:
        print(f"gizleme atlandı ({type(e).__name__}: {str(e)[:120]})")
    try:                                                   # serilere yerleştir (diğer sistemin videoları dahil)
        import yaml
        from . import series as seriesmod
        sers = yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][0].get("series", [])
        meta = storage.load_meta()
        added = seriesmod.sweep(yt, meta, sers, [(k, p["title"]) for k, p in perf.items()]) if channel is None else 0
        if added:
            print(f"seri listelerine {added} video eklendi")
    except Exception as e:
        print(f"seri taraması atlandı ({type(e).__name__}: {str(e)[:120]})")
    ch = yt.channels().list(part="statistics", mine=True).execute().get("items", [{}])[0].get("statistics", {})
    subs = int(ch.get("subscriberCount", 0))
    # İzleme oranları (varsa): Analytics API
    try:
        ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        start = (dt.date.today() - dt.timedelta(days=60)).isoformat()
        for metrics in ("views,engagedViews,averageViewPercentage,averageViewDuration,subscribersGained",
                        "views,averageViewPercentage,averageViewDuration,subscribersGained"):
            try:
                rep = ya.reports().query(ids="channel==MINE", startDate=start, endDate=dt.date.today().isoformat(), metrics=metrics,
                                         dimensions="video", filters="video==" + ",".join(perf), maxResults=50).execute()
                break
            except Exception as e:
                print(f"analiz sorgusu olmadı: {getattr(e, 'reason', '') or str(e)[-300:]}")
                rep = None
        if rep:
            print(f"analiz: {len(rep.get('rows', []))} video için oran verisi")
            cols = [c["name"] for c in rep["columnHeaders"]]
            for row in rep.get("rows", []):
                d = dict(zip(cols, row))
                p = perf.get(d["video"])
                if p:
                    p["avg_pct"] = round(float(d.get("averageViewPercentage", 0)), 1)
                    p["avg_sec"] = round(float(d.get("averageViewDuration", 0)), 1)
                    if d.get("subscribersGained") is not None and d.get("views") is not None:
                        p["subs"] = int(d["subscribersGained"])
                        p["analytics_views"] = int(d["views"])
                    if "engagedViews" in d and d.get("views"):
                        p["engaged_pct"] = round(100 * float(d["engagedViews"]) / max(1, float(d["views"])), 1)
    except Exception as e:
        print(f"analiz: Analytics API kullanılamadı ({type(e).__name__}); yalnızca sayılar")
    return perf, subs


def subscriber_leaders(perf):
    """Aynı Analytics sorgusundaki izlenme ve kazanılan abone sayılarını karşılaştır."""
    ranked = []
    for p in perf.values():
        views = p.get("analytics_views") or 0
        subs = p.get("subs") or 0
        if p.get("age_h", 0) >= 24 and views >= 1000 and subs > 0:
            ranked.append((1000 * subs / views, p))
    ranked.sort(key=lambda pair: (pair[0], pair[1]["subs"]), reverse=True)
    return [f"• {p['title'][:65]} — {p['subs']} abone / {p['analytics_views']} izlenme ({rate:.2f} abone/bin)"
            for rate, p in ranked[:3]]


MATURE_H = 48     # 14 Ara ölçümü: Shorts izlenmesi ilk 1-2 günde doyuyor (izlenme~yaş korelasyonu -0,11); bu yaştan sonra toplam izlenme karşılaştırılabilir
DEAD_VIEWS = 50   # 48 saatte bunun altında kalan video hiç dağıtılmamış: içerik değil dağıtım sorunu, senariste "kötü örnek" diye verilmez
ENGAGED_DEFAULT = 33   # oran verisi olmayan videoda kanal ortalaması


def learn_score(p):
    """Öğrenme sırası: toplam izlenme x izlenip geçilmeyen oran. 14 Ara (27 video): izlenme ile geçilmeyen oran +0,43,
    ortalama izlenme yüzdesi -0,17 korelasyon veriyor; eski ölçü (günlük izlenme x izlenme yüzdesi) yalnız en yeni videoyu öne çıkarıyordu."""
    return p.get("views", 0) * (1 + (p.get("engaged_pct") or ENGAGED_DEFAULT) / 100)


def distribution(perf):
    """48 saatini dolduran videolar: kaçı hiç dağıtılmadı, kaçı ilk dağıtım basamağını (~1000) aştı."""
    old = [p.get("views", 0) for p in (perf or {}).values() if p.get("age_h", 0) >= MATURE_H]
    return dict(n=len(old), dead=sum(1 for v in old if v < DEAD_VIEWS), seed=sum(1 for v in old if v >= 900),
                big=sum(1 for v in old if v >= 1500), median=sorted(old)[len(old) // 2] if old else 0)


def distribution_line(perf):
    d = distribution(perf)
    if not d["n"]:
        return ""
    return (f"48 saatini dolduran {d['n']} videodan {d['dead']} tanesi hiç dağıtılmadı ({DEAD_VIEWS} izlenme altı), "
            f"{d['seed']} tanesi 900'ü, {d['big']} tanesi 1500'ü geçti; medyan {d['median']}")


MIN_GROUP = 3     # bundan az videolu grup karşılaştırmaya girmez (tek video tesadüf)


def _group(ps):
    """Bir video grubunun özeti: medyan izlenme, ölü/900+ sayısı, dağıtılanlarda ortalama geçilmeyen oran."""
    views = sorted(p.get("views", 0) for p in ps)
    eng = [p["engaged_pct"] for p in ps if p.get("engaged_pct") and p.get("views", 0) >= DEAD_VIEWS]
    return dict(n=len(views), median=views[len(views) // 2] if views else 0, dead=sum(1 for v in views if v < DEAD_VIEWS),
                seed=sum(1 for v in views if v >= 900), engaged=round(sum(eng) / len(eng), 1) if eng else None)


def breakdown(perf):
    """16 Ara: 48 saatini dolduran Fabrika videolarını biçime (belgesel / önceki tarz) ve yayın saatine göre karşılaştırır.
    Dönen: (biçim grupları, saat grupları); her biri {etiket: _group özeti}. Yalnız ölçer, hiçbir kararı değiştirmez."""
    old = [p for p in (perf or {}).values() if p.get("age_h", 0) >= MATURE_H and p.get("source", "fabrika") == "fabrika" and p.get("pub_h") is not None]
    fmt, slot = {}, {}
    for p in old:
        fmt.setdefault("belgesel" if p.get("belgesel") else "önceki tarz", []).append(p)
        slot.setdefault(p["pub_h"], []).append(p)
    keep = lambda d: {k: _group(v) for k, v in sorted(d.items(), key=lambda kv: str(kv[0])) if len(v) >= MIN_GROUP}
    return keep(fmt), keep(slot)


def opening(perf):
    """19 Ara açılış A/B testi: 48 saatini dolduran videolar açılış koluna (hızlı / sakin) göre. Kol başına MIN_GROUP video dolmadan boş döner."""
    arms = {}
    for p in (perf or {}).values():
        if p.get("age_h", 0) >= MATURE_H and p.get("acilis") in ("hizli", "sakin"):
            arms.setdefault(p["acilis"], []).append(p)
    if len(arms) < 2 or min(len(v) for v in arms.values()) < MIN_GROUP:
        return {}
    return {k: _group(arms[k]) for k in ("hizli", "sakin")}


def footage_groups(perf):
    """22 Ara: 48 saatini dolduran belgesel videolar, render edilen hâlindeki gerçek çekim sahnesi sayısına göre (0 / 1-2 / 3+).
    "Gerçek stok çekim" diye üretilen videoların kaçı gerçekten çekimle çıkıyor ve izlenme farkı var mı? MIN_GROUP'tan küçük grup girmez."""
    gs = {}
    for p in (perf or {}).values():
        if p.get("age_h", 0) >= MATURE_H and p.get("source", "fabrika") == "fabrika" and p.get("belgesel") and p.get("real") is not None:
            gs.setdefault("hiç yok" if p["real"] == 0 else ("1-2 sahne" if p["real"] <= 2 else "3+ sahne"), []).append(p)
    return {k: _group(gs[k]) for k in ("hiç yok", "1-2 sahne", "3+ sahne") if len(gs.get(k, [])) >= MIN_GROUP}


NESIL = "25ara"       # üretim yönteminin sürümü: büyük bir değişiklikte yeni ad ver, rapor önceki ve yeni videoları ayrı gösterir


def nesil_groups(perf):
    """25 Ara: 24-25 Ara gecesinin değişiklikleri (açılış yarışı, ilk karede sonuç, ölü hava, en az 4 gerçek çekim, renk) işe yaradı mı?
    Son 14 gün, 48 saat+, belgesel, ikiz hariç: önceki yöntem ile NESIL. Ayrıca yeni videolarda açılış karesi gerçek çekim mi yapay görsel mi."""
    son = [p for p in (perf or {}).values() if MATURE_H <= p.get("age_h", 0) <= 336 and p.get("source", "fabrika") == "fabrika"
           and p.get("belgesel") and p.get("format") != "ikiz"]
    yeni = [p for p in son if p.get("nesil") == NESIL]
    gs = {"önceki yöntem": [p for p in son if p.get("nesil") != NESIL], "yeni yöntem": yeni,
          "yeni, ilk kare gerçek": [p for p in yeni if p.get("hook_real") is True], "yeni, ilk kare yapay": [p for p in yeni if p.get("hook_real") is False]}
    return {k: _group(v) for k, v in gs.items() if len(v) >= MIN_GROUP} if len(yeni) >= MIN_GROUP else {}


def breakdown_lines(perf):
    fmt, slot = breakdown(perf)
    cell = lambda g: (f"{g['n']} video, medyan {g['median']}, {g['seed']} tanesi 900+, {g['dead']} ölü"
                      + (f", geçilmeyen %{g['engaged']}" if g["engaged"] is not None else ""))
    out = []
    if len(fmt) > 1:
        out.append("🎬 Biçim (48 saat+): " + " | ".join(f"{k}: {cell(g)}" for k, g in fmt.items()))
    if len(slot) > 1:
        out.append("🕐 Yayın saati (48 saat+): " + " | ".join(f"{k:02d}: {cell(g)}" for k, g in slot.items()))
    arms = opening(perf)
    if arms:
        out.append("🎬 Açılış testi (48 saat+): " + " | ".join(f"{'hızlı' if k == 'hizli' else 'sakin'}: {cell(g)}" for k, g in arms.items()))
    fg = footage_groups(perf)
    if fg:                                              # tek grup da yazılır: "hepsi çekimsiz çıkıyor" da bir bulgu
        out.append("🎥 Gerçek çekim (48 saat+, belgesel): " + " | ".join(f"{k}: {cell(g)}" for k, g in fg.items()))
    ng = nesil_groups(perf)
    if ng:
        out.append(f"🆕 Yöntem {NESIL} (48 saat+): " + " | ".join(f"{k}: {cell(g)}" for k, g in ng.items()))
    return out


def pace_line(hist, targets=(500, 1000)):
    """Abone hızı ve YPP eşiklerine uzaklık: son 7 günün (yoksa eldeki en eski kaydın) farkından günlük artış."""
    days = sorted((hist or {}).items())
    if len(days) < 2:
        return ""
    last_day, now = days[-1]
    ref = [(d, n) for d, n in days if (dt.date.fromisoformat(last_day) - dt.date.fromisoformat(d)).days <= 7][0]
    span = (dt.date.fromisoformat(last_day) - dt.date.fromisoformat(ref[0])).days
    if span < 1:
        return ""
    rate = (now - ref[1]) / span
    goal = next((t for t in targets if now < t), None)
    eta = f"; {goal} aboneye bu hızla ~{round((goal - now) / rate)} gün" if goal and rate > 0 else (f"; bu hızla {goal} aboneye ulaşılamaz" if goal else "")
    return f"📈 Abone hızı: {span} günde {now - ref[1]:+d} ({rate:.1f}/gün), şimdi {now}{eta}"


def views90(account="demiryolu_yt", today=None, service=None):
    """25 Ara: YPP'nin Shorts koşulu son 90 günün izlenmesine bakar; bunu hiç ölçmüyorduk (`pace_line` yalnız abone).
    Kanalın son 90 gündeki toplam izlenmesi ve varsa nitelikli (izlenip geçilmeyen, `engagedViews`) izlenmesi: {"views", "engaged"}.
    Analytics API yoksa ya da veri gelmezse None; raporu durdurmaz. Kanallarda yalnız Shorts var, o yüzden kanal toplamı kullanılır."""
    if service is None:
        from googleapiclient.discovery import build
        service = build("youtubeAnalytics", "v2", credentials=_creds(account), cache_discovery=False)
    end = today or dt.date.today()
    for metrics in ("views,engagedViews", "views"):
        try:
            rep = service.reports().query(ids="channel==MINE", startDate=(end - dt.timedelta(days=90)).isoformat(), endDate=end.isoformat(),
                                          metrics=metrics).execute()
        except Exception as e:
            print(f"90 günlük izlenme sorgusu olmadı ({metrics}): {getattr(e, 'reason', '') or str(e)[-200:]}")
            continue
        rows = rep.get("rows") or []
        if not rows:
            return None
        d = dict(zip([c["name"] for c in rep["columnHeaders"]], rows[0]))
        return {"views": int(d.get("views") or 0), "engaged": int(d["engagedViews"]) if d.get("engagedViews") is not None else None}
    return None


YPP_REKLAM = (1000, 10_000_000)      # reklam geliri: 1.000 abone + son 90 günde 10 milyon nitelikli Shorts izlenmesi (YouTube Yardım 72851, 25 Ara'da doğrulandı)
YPP_ARA = (500, 3_000_000)           # ara basamak (üyelik, Süper Teşekkür; reklam payı YOK): 500 abone + 3 milyon (YouTube Yardım 13429240)


def _binlik(n):
    return f"{n:,}".replace(",", ".")


def ypp_line(subs, v90):
    """YPP'ye uzaklık satırı. Eşik nitelikli izlenmeyle ölçülür; `engaged` yoksa ham izlenme yazılır ve öyle adlandırılır."""
    if not v90 or subs is None:
        return ""
    nitelikli = v90.get("engaged") is not None
    n = v90["engaged"] if nitelikli else v90.get("views")
    if n is None:
        return ""
    pct = lambda hedef: f"{100 * n / hedef:.2f}".rstrip("0").rstrip(".") or "0"
    return (f"💰 YPP (reklam geliri): abone {subs}/{_binlik(YPP_REKLAM[0])}, son 90 günde {_binlik(n)} {'nitelikli' if nitelikli else 'ham'} izlenme / 10 milyon"
            f" (%{pct(YPP_REKLAM[1])}; günde ~{_binlik(round(n / 90))}, gereken ~111.000). Ara basamak (500 abone + 3 milyon, reklam yok): %{pct(YPP_ARA[1])}")


def other_channels(chans=None):
    """Ana (ilk) kanal dışındaki, YouTube hesabı tanımlı kanallar: [(kanal kimliği, hesap)]."""
    if chans is None:
        import yaml
        chans = yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"]
    out = []
    for ch in chans[1:]:
        acct = ((ch.get("platforms") or {}).get("youtube") or {}).get("account")
        if acct:
            out.append((ch["id"], acct))
    return out


def collect_others(meta, today, chans=None, fetch=None, fetch90=None):
    """20 Ara: ana kanal dışındaki kanalların (PromptLab Facts) izlenme ve abone verisi meta["perf_other"][kanal] altına yazılır.
    14 Ara'dan beri İngilizce kanal hiç ölçülmüyordu; 19 Ara'da otomatik yayın açıldı. Bir kanalın hatası ötekileri ve ana raporu durdurmaz.
    Yayınlanmış videosu olmayan kanalın eski kaydına dokunulmaz. Dönen: verisi yenilenen kanal kimlikleri."""
    done = []
    for cid, acct in other_channels(chans):
        try:
            got = (fetch or collect)(acct, cid)
        except Exception as e:
            print(f"{cid}: veri alınamadı ({type(e).__name__}: {str(e)[:160]})")
            continue
        if not got:
            print(f"{cid}: kanalda video yok")
            continue
        perf, subs = got
        o = meta.setdefault("perf_other", {}).setdefault(cid, {})
        hist = o.get("subs_hist") or {}
        hist[today] = subs
        o.update(perf=perf, subs=subs, at=today, subs_hist=dict(sorted(hist.items())[-60:]))
        f90 = fetch90 or (views90 if fetch is None else None)          # testte sahte `fetch` verilince gerçek API'ye gidilmez
        try:
            v90 = f90(acct) if f90 else None
            if v90:
                o["ypp"] = dict(v90, at=today)
        except Exception as e:
            print(f"{cid}: 90 günlük izlenme alınamadı ({type(e).__name__}: {str(e)[:120]})")
        done.append(cid)
    return done


def other_lines(meta, top=3):
    """Öteki kanalların rapor satırları: abone, video sayısı, toplam izlenme, dağıtım özeti ve en çok izlenen `top` video."""
    out = []
    for cid, o in sorted((meta.get("perf_other") or {}).items()):
        perf = o.get("perf") or {}
        if not perf:
            continue
        out.append(f"🌍 {cid}: {o.get('subs', 0)} abone, {len(perf)} video, toplam {sum(p.get('views', 0) for p in perf.values())} izlenme")
        dist = distribution_line(perf)
        if dist:
            out.append("   " + dist)
        yl = ypp_line(o.get("subs"), o.get("ypp"))
        if yl:
            out.append("   " + yl)
        for p in sorted(perf.values(), key=lambda p: -p.get("views", 0))[:top]:
            out.append(f"   • {p.get('views', 0)} izl. ({p.get('age_h', 0)} sa)"
                       + (f", geçilmeyen %{p['engaged_pct']}" if p.get("engaged_pct") else "") + f" - {p.get('title', '')[:45]}")
    return out


def prompt_block(meta):
    """Fikir istemine eklenecek gerçek performans özeti. Doymuş (48 saat+) videolar toplam izlenme ve geçilmeyen orana göre sıralanır;
    hiç dağıtılmayanlar kötü örnek sayılmaz. Yeterli doymuş video yoksa en az 24 saatlik videolara düşer."""
    day = [p for p in (meta.get("perf") or {}).values() if p.get("age_h", 0) >= 24]
    if len(day) < 3:
        return ""
    old = [p for p in day if p.get("age_h", 0) >= MATURE_H]
    pool = old if len(old) >= 6 else day
    shown = [p for p in pool if p.get("views", 0) >= DEAD_VIEWS]
    perf = sorted(shown if len(shown) >= 3 else pool, key=learn_score, reverse=True)
    fmt = lambda p: (f"- \"{p['title']}\": {p.get('views', 0)} izlenme" + (f", ortalama %{p['avg_pct']} izlendi" if p.get("avg_pct") else "")
                     + (f", izlenip geçilmeyen %{p['engaged_pct']}" if p.get("engaged_pct") else "")
                     + (f" [kalıp: {p['format']}]" if p.get("format") else ""))
    n = min(3, len(perf) // 2)                        # az videoda iyi/kötü listeleri çakışmasın
    top, low = perf[:n], perf[-n:]
    leaders = subscriber_leaders(meta["perf"])
    growth = ("\nABONE KAZANDIRANLAR (en az 24 saat ve 1000 izlenme):\n" + "\n".join(leaders)
              + "\nBu örneklerden birinin anlatım tekniğini yeni bir konuda dene. İzlenmesi düşükse açılışı değiştir, anlatımı koru. Başlığı ve konuyu tekrarlama.\n") if leaders else ""
    return ("\nGERÇEK İZLEYİCİ VERİSİ (en önemli kural bu: izleyicinin sevdiğini yap):\nEN İYİ GİDENLER:\n" + "\n".join(map(fmt, top))
            + "\nEN KÖTÜ GİDENLER:\n" + "\n".join(map(fmt, low))
            + "\nİyi gidenlerin konu türüne, kanca tarzına ve merak unsuruna benzer bir video yap (konuyu tekrar etme); "
              "kötü gidenlerin kalıplarından kaçın. Bu kanalda izlenmeyle en çok örtüşen ölçü izlenip geçilmeyen oran (ilk saniyede kaydırılmamak): "
              "açılışı, bu oranı yüksek örneklerdeki gibi kur.\n" + growth)



def acilis_ligi(perf, n=8):
    """24 Ara: açılışların gerçek tutma sıralaması (izlenip geçilmeyen oran). 35 dağıtılan videoda izlenmeyle ilişkisi +0,41, ortalama izlenme
    yüzdesininki -0,03; yazar bunu yalnız 3 iyi / 3 kötü örnekten görüyordu. 10'dan az ölçülmüş video varsa boş."""
    p = [x for x in (perf or {}).values() if x.get("engaged_pct") and x.get("views", 0) >= DEAD_VIEWS and x.get("age_h", 0) >= 24]
    if len(p) < 10:
        return ""
    p.sort(key=lambda x: -x["engaged_pct"])
    n = min(n, len(p) // 2)
    row = lambda x: f"%{x['engaged_pct']:.0f} · {x.get('views', 0)} izl. · {x['title']}"
    return ("\nAÇILIŞ LİGİ (izleyicinin kaydırmayıp kaldığı oran):\nTUTAN AÇILIŞLAR:\n" + "\n".join(map(row, p[:n]))
            + "\nKAYDIRILAN AÇILIŞLAR:\n" + "\n".join(map(row, p[-n:])) + "\n")


def learn_block(meta, ch_id, primary):
    """Yazara verilecek izleyici verisi. Öteki kanal kendi verisinden öğrenir; kendi ligi dolana kadar ana kanalın açılış ligini de görür."""
    if ch_id == primary:
        return prompt_block(meta) + acilis_ligi(meta.get("perf"))
    own = ((meta.get("perf_other") or {}).get(ch_id) or {}).get("perf") or {}
    lig = acilis_ligi(own)
    if not lig and (ana := acilis_ligi(meta.get("perf"))):
        lig = "\nAynı konuları işleyen kardeş kanalın verisi (dili farklı, konuyu ve soru biçimini örnek al):" + ana
    return prompt_block({"perf": own}) + lig


def _changes(a, b):
    """İki motor sürümü arasındaki değişikliklerin ilk satırları (GitHub karşılaştırma API'si)."""
    import subprocess
    if not (a and b) or a == b:
        return []
    r = subprocess.run(["gh", "api", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'srhtcnbz/fabrika-')}/compare/{a}...{b}",
                        "--jq", ".commits[].commit.message"], capture_output=True, text=True)
    msgs = [l for l in r.stdout.splitlines() if l and not l.startswith(("Co-Authored", "Claude-Session", "docs:"))]
    return [m[:70] for m in msgs if not m.startswith(" ")][-3:]


def progress(perf):
    """Gelişim tablosu: her video için motor sürümü, o sürümde ne değişti, öz puan ve gerçek izleyici sonucu."""
    q = [it for it in storage.load_queue() if it.get("engine") and isinstance(it.get("results"), dict) and it["results"].get("youtube")]
    if not q:
        return []
    out, prev, best_s, best_v = ["\n📈 Gelişim tablosu (en yeni altta):"], None, 0, 0
    for it in q[-7:]:
        p = perf.get(it["results"]["youtube"], {})
        sc, pdays = it.get("score") or 0, p.get("per_day", 0)
        rec = (" 🏆puan" if sc > best_s and best_s else "") + (" 🏆izlenme" if pdays > best_v and best_v and p.get("age_h", 0) >= 24 else "")
        best_s, best_v = max(best_s, sc), max(best_v, pdays if p.get("age_h", 0) >= 24 else 0)
        ch = _changes(prev, it["engine"])
        out.append(f"{it['day'][5:10]} | öz puan {sc or '-'}/10 | {pdays:.0f} izl./gün" + (f" | %{p['avg_pct']} izlendi" if p.get("avg_pct") else "")
                   + rec + (f"\n   yenilik: {'; '.join(ch)}" if ch else ""))
        prev = it["engine"]
    last = q[-1]
    lp = perf.get(last["results"]["youtube"], {})
    verdict = ("✅ Son video öz puanda şimdiye kadarki en iyi." if (last.get("score") or 0) >= best_s
               else "⚠️ Son video öz puanda önceki en iyinin altında; nedenleri bir sonraki videoya düzeltme olarak verildi.")
    out.append(verdict + (" (İzlenme karşılaştırması 24 saat sonra.)" if lp.get("age_h", 99) < 24 else ""))
    return out


def run(force=False):
    """Günde bir kez: veriyi topla, meta'ya yaz, Telegram'a rapor gönder."""
    meta = storage.load_meta()
    today = dt.date.today().isoformat()
    if meta.get("perf_at") == today and not force:
        return
    got = collect()
    if not got:
        return
    perf, subs = got
    meta["perf"], meta["perf_at"] = perf, today
    meta["channel_titles"] = [p["title"] for p in perf.values()][:50]
    hist = meta.setdefault("subs_hist", {})
    hist[today] = subs
    meta["subs_hist"] = dict(sorted(hist.items())[-60:])
    try:                                                # 25 Ara: YPP'nin Shorts koşuluna uzaklık (son 90 günün izlenmesi)
        v90 = views90()
        if v90:
            meta["ypp"] = dict(v90, at=today)
    except Exception as e:
        print(f"90 günlük izlenme atlandı ({type(e).__name__}: {str(e)[:160]})")
    try:                                                # öteki kanallar (PromptLab Facts): yalnız ölçüm, ana raporu durdurmaz
        collect_others(meta, today)
    except Exception as e:
        print(f"öteki kanallar atlandı ({type(e).__name__}: {str(e)[:160]})")
    storage.save_meta(meta)
    prev = [v for k, v in sorted(hist.items()) if k < today]
    rows = sorted(perf.values(), key=lambda p: -p["per_day"])
    total = sum(p["views"] for p in perf.values())
    dg = notify.take_digest(meta)                       # sessiz mod: dünden bu yana üretilen/yayınlanan videolar
    if dg:
        storage.save_meta(meta)
    lines = (["🗓 Son 24 saat:"] + [f"• {x}" for x in dg] + [""] if dg else []) + [f"📊 Kanal raporu: {subs} abone" + (f" ({subs - prev[-1]:+d})" if prev else "") + f", son {len(perf)} videoda {total} izlenme"]
    dist = distribution_line(perf)
    if dist:
        lines.append("🚦 Dağıtım: " + dist)
    lines += breakdown_lines(perf)
    tl = tech_lines(perf)
    if len(tl) > 1:                                     # 21 Ara: rapora yalnız işaretli video varsa girer (temiz günlerde yer tutmasın); özet her zaman perf_table'da
        lines += tl
    pace = pace_line(meta["subs_hist"])
    if pace:
        lines.append(pace)
    yl = ypp_line(subs, meta.get("ypp"))
    if yl:
        lines.append(yl)
    leaders = subscriber_leaders(perf)
    if leaders:
        lines[0:0] = ["🌱 Abone kazanım oranı (en az 24 saat ve 1000 izlenme, Analytics):", *leaders, ""]
    for p in rows[:8]:
        extra = (f", %{p['avg_pct']} izlendi" if p.get("avg_pct") else "") + (f", geçilmeyen %{p['engaged_pct']}" if p.get("engaged_pct") else "")
        lines.append(f"• {p['views']} izl. ({p['per_day']:.0f}/gün){extra} - {p['title'][:45]}")
    try:
        import yaml
        from . import series as seriesmod
        sers = yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][0].get("series", [])
        st = sorted(seriesmod.stats(sers, perf).items(), key=lambda kv: -(kv[1]["avg"] or -1))
        lines.append("\n📚 Seriler (günlük izlenme ort.):")
        for name, v in st:
            if v["all"]:
                lines.append(f"• {name}: {v['all']} video" + (f", {v['avg']:.0f}/gün" if v["avg"] is not None else ", veri bekliyor")
                             + (f", %{v['pct']} izlendi" if v["pct"] else ""))
        untried = [n for n, v in st if not v["all"]]
        if untried:
            lines.append("• Henüz denenmedi: " + ", ".join(untried))
    except Exception as e:
        print(f"seri tablosu atlandı ({type(e).__name__})")
    try:
        import yaml
        from . import fragman
        lines += fragman.report(yaml.safe_load(open("channels.yaml", encoding="utf-8"))["channels"][0], perf)
    except Exception as e:
        print(f"fragman tablosu atlandı ({type(e).__name__})")
    try:
        lines += progress(perf)
    except Exception as e:
        print(f"gelişim tablosu atlandı ({type(e).__name__})")
    if not any(p.get("avg_pct") for p in perf.values()):
        lines.append("\nℹ️ İzlenme oranlarını (videonun ne kadarının izlendiği) göremiyorum. YouTube bağlantısını /youtube ile yenileyince "
                     "analiz izni de istenecek; ver ki sistem neyin tuttuğunu daha iyi öğrensin.")
    ol = other_lines(meta)
    if ol:                                              # rapor 3900 karakterde kesilir: öteki kanal özeti sona değil, seri tablosundan önceye
        i = next((k for k, l in enumerate(lines) if l.startswith("\n📚")), len(lines))
        lines[i:i] = [""] + ol
    notify.info("\n".join(lines)[:3900])