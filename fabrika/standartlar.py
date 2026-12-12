"""Viral Shorts kalite standartları: TEK doğruluk kaynağı (eşikler burada).
Kaynak: 13 viral Short ölçümü (viral-kare-analiz-2026-11-27, rapor.md / standartlar.json). Eşikler küçük örnekten türetildi;
gerçek izlenme verisiyle yeniden kalibre edilmeli.

Kullanım yerleri:
- fabrika/kalite_kontrol.py  -> render sonrası ffprobe/ffmpeg ölçümü (video dosyası)
- kontrol_spec() (aşağıda)    -> render ÖNCESİ sahne spec'i denetimi (kelime sayısı, kanca, çekim süresi, ...)
- motor_ayarlari()            -> engine.html / engine3d.js'e giden görsel/altyazı ayarları (spec["kalite"])
- music.py / video.py         -> LUFS hedefi, SFX senkronu, bitiş kuralı
Seviye: "zorunlu" ihlali = BAŞARISIZ, "tavsiye" ihlali = UYARI."""
import re

SURUM = "2026-11-27"

# ---------------------------------------------------------------- biçim / süre
FORMAT = dict(width=1080, height=1920, fps_min=30)
SURE = dict(hedef_min_s=18, hedef_max_s=32, max_s=59)   # 27 Kas: 35-48 sn'lik videolar ~1000 izlenmede takıldı; hızlı büyüyen TR bilim Shorts'ları 15-35 sn

# ---------------------------------------------------------------- 0-2 sn kanca, anında hareket
HAREKET = dict(
    ydif_ilk1s_min=8,            # ilk 1 sn ortalama YDIF
    ydif_ilk3s_ort_min=10,       # ilk 3 sn ortalaması
    ydif_sn_min=4,               # her saniyede en az
    ydif_sn_uyum_orani=0.95,     # saniyelerin en az bu oranı ydif_sn_min'i geçmeli
    ydif_ort_min=10,             # video ortalaması
    tepe_esigi_kat=1.5,          # "hareket tepesi" = ortalamanın 1.5 katı
    tepe_pencere_s=8,            # her pencerede >=1 tepe
    doruk_konum_oran=(0.55, 0.9),
)
KANCA = dict(
    metin_gorunur_max_s=0.5,     # kanca metni en geç 0.5 sn'de ekranda
    kanca_kelime=(4, 8),
    ses_baslangic_max_s=0.3,
    rms_ilk_s_min_db=-30,
    kamera_kaydirma_min=0.10,    # çekim boyunca kadrajın >=%10'u kadar kayma (motor: varsayılan yavaş yaklaşma)
)
KANCA_KALIPLARI = re.compile(r"(\?|\bne olur\b|\bolsaydı\b|\bolsa\b|\bya\b|\bwhat if\b|\bif\b|\bhiç\b|\bneden\b|\bnasıl\b|\bpeki\b)", re.I)

# ---------------------------------------------------------------- kesim / sahne ritmi
RITIM = dict(
    ort_cekim_min_s=2.0,
    ort_cekim_max_s=5.0,
    sabit_kamera_cekim_max_s=6.0,
    surekli_kamera_cekim_max_s=14.0,
    sahne_degisim_aralik_s=(4, 6),   # tavsiye: aynı kompozisyon <=6 sn
    kesim_sahne_esigi=0.12,          # ffmpeg select scene>0.12
    kesim_tekillestirme_s=0.5,
    rehook_aralik_s=(6, 8),
    sahne_dur_hedef_s=(2.0, 5.0),    # senaryo: sahne süresi hedefi (spec denetimi + prompt)
    sahne_dur_uyari_max_s=6.5,
    max_sahne=12,
)

# ---------------------------------------------------------------- altyazı
ALTYAZI = dict(
    kelime_ekran_min=2,
    kelime_ekran_max=4,          # motor öbek boyu (chunks)
    kelime_ekran_hard_max=7,
    satir_max=2,
    degisim_per_sn=(0.8, 1.3),
    kontrast_min=7,
    y_orani=(0.70, 0.82),        # dikey konum (alt %10 güvenli alan boş)
    y_orani_hedef=0.725,         # motorun kullandığı konum
    font_yuksekligi_min_px=56,
    font_px=76,
    vurgu_rengi="amber",         # konuşulan kelime vurgulu
    ilk_metin_max_s=0.5,
)

# ---------------------------------------------------------------- ses
SES = dict(
    lufs_hedef=-12.0,
    tolerans=2.5,
    true_peak_max_dbtp=-1.0,
    lra_max=6.0,
    sessizlik_gurultu_db=-40,
    sessizlik_tespit_s=0.15,
    sessizlik_toplam_max_s=0.5,
    sessizlik_tek_max_s=0.3,
    onset_per_sn_min=1.5,        # >=6 dB / 100 ms RMS sıçraması
    onset_sicrama_db=6.0,
    sfx_senkron_ms=80,
    rms_pencere_s=0.1,
    # loudnorm: darbeli karışımda limiter ~2 LU düşürür -> I=-11 ile ölçülen ~-13 (hedef -12±2.5); eski: hedef -12 LUFS, TP -1.5 (ölçüm sınırı -1'in altında kalsın), LRA 6
    norm_I=-10.5, norm_TP=-1.5, norm_LRA=6,
)

# ---------------------------------------------------------------- bitiş / loop
BITIS = dict(
    mod_a_son_replik_max_s=1.5,     # punchline: son replik <=1.5 sn
    mod_b_ilk_son_kare_mae_max=12,  # loop: son kare ≈ ilk kare
    son_rms_pencere_s=0.3,
    son_rms_min_db=-30,             # kesik bitiş: son 0.3 sn sessiz değil (müzik fade-out YOK)
    loop_karisim_s=0.6,             # spec["loop"]=="gorsel": son 0.6 sn ilk kareye çapraz geçiş
    varsayilan_mod="punchline",
)

# ---------------------------------------------------------------- 3B/2B görsel kalite (engine3d.js)
GORSEL = dict(
    pozlama=1.12,                # tone mapping exposure
    kontrast=1.14,               # renk derecelendirme: kontrast
    doygunluk=1.12,
    vinyet=0.22,                 # kenar karartma (odak/derinlik)
    golge=True,                  # anahtar ışık gölge düşürür
    golge_harita=2048,
    sis_uzay=0.0,                # uzayda sis yok (yıldızlar kaybolmasın); derinlik rim ışık + vinyet ile
    kenar_isigi=True,            # arkadan rim ışık: nesne arka plandan ayrılır
    kamera_it=0.14,              # kamera yoksa varsayılan yavaş yaklaşma (çekim boyunca kadrajın %14'ü)
    kamera_baslangic_hizi=True,  # ease-out: hareket ilk karede başlar
)

# ---------------------------------------------------------------- kinetik katman (engine.html kinetik() + music.make_sfx ortak darbe ızgarası)
KINETIK = dict(
    aralik_s=0.5,        # darbe ızgarası: sahne başından itibaren her 0.5 sn (görüntü punch-zoom + flaş + SFX vuruşu aynı anda) -> 2 vuruş/sn
    zoom=0.03,          # darbe anında ek ölçek
    flas=0.0,             # KAPALI (Serhat kararı 2026-11-27): darbe flaşı yok
    sarsinti_px=0,       # KAPALI (Serhat kararı 2026-11-27): darbe sarsıntısı yok
    roll_derece=0.8,
    salinim_zoom=0.012,  # sürekli yumuşak nefes (kare kare hareket tabanı)
    salinim_px=12,       # sürekli yumuşak sallanma     # sürekli hafif yalpalama
    sahne_basi_zoom=0.09,  # sahne başı "whip" yaklaşma
    sahne_basi_flas=0.0,  # KAPALI: sahne başı flaşı yok
    doruk_kat=1.4,       # videonun ~%72'sinde yoğunluk zirvesi (doruk kuralı)
    doruk_konum=0.72,
)

# ---------------------------------------------------------------- ritim profilleri (1 Ara, Serhat: "hep aynı kalıp, fazla hareketli; konuya göre değişsin")
# KINETIK yukarıdaki 'enerjik' profildir. Her video konusuna göre bir profil alır; sayılar videodan videoya ±%20 oynar (başlığa bağlı tohum).
# gecis_s: sahne açılış süresi (0 ~ sert kesim); sfx_vurus/sfx_whoosh: efekt sesi kazancı (0 = yok); kamera_it: 3D kamera yaklaşması; bpm: müzik temposu.
RITIMLER = {
    "sakin":   dict(aralik_s=2.0, zoom=0.006, roll_derece=0.0, salinim_zoom=0.004, salinim_px=3, sahne_basi_zoom=0.02,
                    doruk_kat=0.5, gecis_s=0.6, sfx_vurus=0.0, sfx_whoosh=0.35, kamera_it=0.08, bpm=70),
    "dengeli": dict(aralik_s=1.0, zoom=0.015, roll_derece=0.3, salinim_zoom=0.007, salinim_px=6, sahne_basi_zoom=0.05,
                    doruk_kat=0.9, gecis_s=0.4, sfx_vurus=0.5, sfx_whoosh=0.7, kamera_it=0.11, bpm=84),
    "enerjik": dict(KINETIK, gecis_s=0.25, sfx_vurus=1.0, sfx_whoosh=1.0, kamera_it=0.14, bpm=98),
    "gerilim": dict(aralik_s=1.5, zoom=0.02, roll_derece=0.0, salinim_zoom=0.003, salinim_px=2, sahne_basi_zoom=0.0,
                    doruk_kat=1.8, doruk_konum=0.8, gecis_s=0.05, sfx_vurus=0.8, sfx_whoosh=0.2, kamera_it=0.10, bpm=76),
}
# 9 Ara (Serhat: "daha sinematik, belgesel film gibi"): darbe/sarsıntı/flaş yok, uzun çapraz geçiş, yavaş müzik.
RITIMLER["sinema"] = dict(aralik_s=4.0, zoom=0.0, roll_derece=0.0, salinim_zoom=0.0, salinim_px=0, sahne_basi_zoom=0.0, doruk_kat=0.0,
                          flas=0.0, sarsinti_px=0, sahne_basi_flas=0.0, gecis_s=0.8, sfx_vurus=0.0, sfx_whoosh=0.0, kamera_it=0.05, bpm=64)   # 9 Ara Serhat: geçiş "hışırtı" sesi rahatsız edici
SINEMA_MARKALAR = {"tema_belgesel"}
SINEMA_CEKIM_MAX_S = 8.0     # gerçek çekimde kamera/konu zaten hareket ediyor: belgeselde 6-8 sn'lik plan olağan


def sinema(spec):
    """Belgesel/sinema modu: marka tema_belgesel (gerçek stok çekim, çapraz geçiş, sakin anlatım)."""
    return bool(spec) and spec.get("brand_id") in SINEMA_MARKALAR


RITIM_SERI = {"Uzayın Sırları": "sakin", "Okyanusun Sırları": "sakin", "Dünyanın Tuhaf Yerleri": "sakin", "Gökyüzü Takvimi": "sakin",
              "Teknoloji Nasıl Çalışır": "dengeli", "İnsan Vücudu": "dengeli", "Gündelik Bilim": "dengeli", "Hayvanlar Alemi": "dengeli",
              "Sporun Bilimi": "enerjik", "Bilim Şokları": "enerjik", "Ya Böyle Olsaydı?": "gerilim", "Tarihin Gizemleri": "gerilim",
              "Zihin Oyunları": "gerilim"}


def ritim_sec(istenen=None, seri=None):
    """Konuya göre profil: senaryonun önerdiği ('ritim') geçerliyse o, yoksa serinin varsayılanı, o da yoksa 'dengeli'."""
    if istenen in RITIMLER and istenen != "sinema":       # sinema yalnız sinema markasıyla (video.py) seçilir
        return istenen
    return RITIM_SERI.get(seri, "dengeli")


def kinetik(spec=None):
    """Spec'in ritim profili + videoya özgü küçük sapmalar (aynı spec -> aynı değerler; motor ve SFX aynı ızgarayı kullanır)."""
    import random
    spec = spec or {}
    base = dict(KINETIK, gecis_s=0.25, sfx_vurus=1.0, sfx_whoosh=1.0, kamera_it=GORSEL["kamera_it"], bpm=90)
    base.update(RITIMLER.get(spec.get("ritim"), {}))
    if not spec.get("ritim"):
        return base                                        # eski yol: profil yoksa tam olarak eski değerler
    rnd = random.Random(f"{spec.get('ritim')}:{spec.get('seed', '')}")
    out = {k: (round(v * rnd.uniform(0.8, 1.2), 4) if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("flas", "sarsinti_px", "sahne_basi_flas") else v)
           for k, v in base.items()}
    out["doruk_konum"] = round(rnd.uniform(0.6, 0.85), 2) if "doruk_konum" not in RITIMLER.get(spec["ritim"], {}) else base["doruk_konum"]
    out["aralik_s"] = max(0.4, out["aralik_s"])
    return out


# ---------------------------------------------------------------- kurallar: id -> seviye (kabul kapısı)
SEVIYE = {
    "format_9x16": "zorunlu", "sure": "zorunlu", "ilk_kare_hareket": "zorunlu", "ilk_metin": "zorunlu",
    "ilk_ses": "zorunlu", "cekim_suresi": "zorunlu", "saniye_hareket": "zorunlu", "kamera_hareketi": "zorunlu",
    "altyazi_kelime": "zorunlu", "altyazi_stil": "tavsiye", "lufs": "zorunlu", "sessizlik": "zorunlu",
    "ses_vurus": "tavsiye",   # zorunlu iken karışım SFX ile sesi bastırıyordu (konuşma arka planın 13 dB altına düştü)
    "merak_dongusu": "zorunlu", "doruk": "tavsiye", "loop": "tavsiye",
    "sahne_cesitliligi": "tavsiye", "izlenebilirlik_tek_fikir": "zorunlu",
}


def motor_ayarlari(spec=None):
    """engine.html / engine3d.js'e (spec["kalite"]) giden alt küme. Kinetik katman ve kamera, spec'in ritim profilinden."""
    k = kinetik(spec)
    return dict(altyazi=dict(max_kelime=ALTYAZI["kelime_ekran_max"], y_orani=ALTYAZI["y_orani_hedef"], font_px=ALTYAZI["font_px"]),
                gorsel=dict(GORSEL, kamera_it=k["kamera_it"]), kanca_metin_max_s=KANCA["metin_gorunur_max_s"],
                loop_karisim_s=BITIS["loop_karisim_s"], kinetik=k)


def _kelime(s):
    return len(re.findall(r"\w+", re.sub(r"\*", "", s or ""), re.U))


def kontrol_spec(spec):
    """Render ÖNCESİ/SONRASI (tts süreleri uygulanmış) sahne spec'ini standartlara göre denetler.
    Dönen: [{id, seviye, durum: ok|uyari|basarisiz, mesaj}] — yalnızca ihlaller. Asla istisna fırlatmaz."""
    out = []

    def ihlal(id_, mesaj):
        sev = SEVIYE.get(id_, "tavsiye")
        out.append(dict(id=id_, seviye=sev, durum="basarisiz" if sev == "zorunlu" else "uyari", mesaj=mesaj))
    try:
        sc = spec.get("scenes") or []
        if not sc:
            return [dict(id="sure", seviye="zorunlu", durum="basarisiz", mesaj="sahne yok")]
        durs = [float(s.get("dur", 0)) for s in sc]
        toplam = sum(durs)
        if not SURE["hedef_min_s"] <= toplam <= SURE["max_s"]:
            ihlal("sure", f"toplam süre {toplam:.1f} sn (hedef {SURE['hedef_min_s']}-{SURE['hedef_max_s']}, tavan {SURE['max_s']})")
        elif toplam > SURE["hedef_max_s"]:
            out.append(dict(id="sure", seviye="tavsiye", durum="uyari", mesaj=f"süre {toplam:.1f} sn hedef üstünde (<= {SURE['hedef_max_s']})"))
        ort = toplam / len(sc)
        if not RITIM["ort_cekim_min_s"] <= ort <= RITIM["ort_cekim_max_s"]:
            ihlal("cekim_suresi", f"ortalama sahne süresi {ort:.2f} sn (hedef {RITIM['ort_cekim_min_s']}-{RITIM['ort_cekim_max_s']})")
        tavan = SINEMA_CEKIM_MAX_S if sinema(spec) else RITIM["sabit_kamera_cekim_max_s"]
        uzun = [i for i, d in enumerate(durs) if d > tavan]
        if uzun:
            ihlal("cekim_suresi", f"sahne {uzun} {tavan} sn'den uzun")
        h = sc[0]
        satirlar = " ".join(h.get("lines") or [])
        soru = h.get("say") or satirlar
        if not KANCA_KALIPLARI.search(soru):
            ihlal("izlenebilirlik_tek_fikir", "kanca cümlesi soru/koşul kalıbında değil (ne olur / olsaydı / ? ...)")
        kw = _kelime(satirlar) if satirlar else _kelime(h.get("say", ""))
        lo, hi = KANCA["kanca_kelime"]
        if kw and not lo <= kw <= hi:
            ihlal("ilk_metin", f"kanca metni {kw} kelime (hedef {lo}-{hi})")
        w0 = h.get("words")
        if w0 and w0[0][0] > KANCA["metin_gorunur_max_s"] and not satirlar:
            ihlal("ilk_metin", f"ilk altyazı {w0[0][0]:.2f} sn'de başlıyor (<= {KANCA['metin_gorunur_max_s']})")
        # kelime öbeği boyutu / değişim hızı (konuşma zamanlaması varsa)
        words = [w for s in sc for w in (s.get("words") or [])]
        if words:
            ydur = sum(float(s.get("dur", 0)) for s in sc if s.get("words"))
            hizi = (len(words) / ALTYAZI["kelime_ekran_max"]) / max(ydur, 1e-6)
            lo, hi = ALTYAZI["degisim_per_sn"]
            if hizi > hi * 1.6:
                ihlal("altyazi_kelime", f"altyazı değişimi ~{hizi:.2f}/sn (çok hızlı)")
        # re-hook: her 6-8 sn'de soru/yeni bilgi sinyali (soru işareti / sayı / 'ama'); ardışık sahnelerde 8 sn'den uzun boşluk olmasın
        sinyal = re.compile(r"(\?|\d|\bama\b|\bpeki\b|\basıl\b|\bhalbuki\b|\bşaşırtıcı\b|\bşaşkın\b)", re.I)
        t, son = 0.0, 0.0
        for s, d in zip(sc, durs):
            if sinyal.search((s.get("say") or "") + " " + " ".join(s.get("caption") or []) + " " + str(s.get("bilgi") or "")):
                son = t
            if t + d - son > RITIM["rehook_aralik_s"][1] + 4:
                ihlal("merak_dongusu", f"{son:.0f}-{t + d:.0f} sn arası yeni soru/bilgi (re-hook) yok")
                break
            t += d
        # bitiş: son sahnede loop/punchline
        if spec.get("loop") not in (None, "punchline", "gorsel"):
            ihlal("loop", f"loop modu geçersiz: {spec.get('loop')!r}")
    except Exception as e:  # denetim üretimi asla durdurmasın
        out.append(dict(id="sure", seviye="tavsiye", durum="uyari", mesaj=f"spec denetimi hatası: {type(e).__name__}"))
    return out


def ozet(bulgular):
    b = sum(1 for x in bulgular if x["durum"] == "basarisiz")
    u = sum(1 for x in bulgular if x["durum"] == "uyari")
    return f"{b} başarısız, {u} uyarı"
