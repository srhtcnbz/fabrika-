---
title: Günlük gelişim günlüğü
type: history
created: 2026-11-24
updated: 2026-12-06
sources:
  - code: fabrika/ornek_senaryo.json
  - code: fabrika/render_scenes.py
  - code: fabrika/frame_split.py
  - code: tests/test_frame_split.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/look.py
  - code: tests/test_look.py
  - code: fabrika/photos.py
  - code: tests/test_photos.py
verified_at: 76c3cdf
---

# Günlük gelişim günlüğü

Her gün yapılan küçük, geri alınabilir iyileştirmeler. Akış için [[calisma-akisi]], 3D motor için [[3d-motor]].

## 2026-11-24

### Ne denendi
Render aşamasını paralelleştirmek (Actions bulgusu: render ~26 dk / 1253 kare, ~1.25 sn/kare, `generate` timeout'u 40 dk).
Kareler `FABRIKA_RENDER_WORKERS` kadar alt sürece bölünür; her süreç kendi Chromium'unu açar
(`fabrika/render_scenes.py` `_render_parallel`, `_worker_main`). Bölme mantığı saf yardımcıda:
`fabrika/frame_split.py` (`split_ranges`, `resolve_workers`), testi `tests/test_frame_split.py`.

### Neden güvenli
`draw(t)` (`fabrika/engine.html`, `fabrika/engine3d.js`) kareler arası durum tutmuyor: rastgelelik tohumlu `rng(seed)`,
tembel önbellekler (`_fit3`, `_ch`, `_3d`, GRAIN) yalnızca sahne verisinden türüyor, `Math.random`/`Date.now` yok.
Doğrulama: aynı kare sıralı 0..70 sonrası, taze sayfada ve geri-ileri çağrıda aynı JPEG özetini verdi; 1 ve 4 işçiyle
üretilen 184 JPEG karenin hepsi bayt bayt aynı.

### Varsayılan ve geri dönüş
- Varsayılan: `min(CPU, 4)` işçi. `FABRIKA_RENDER_WORKERS=1` paralelliği kapatır. Geçersiz değer -> varsayılan, 0/negatif -> 1.
- Herhangi bir işçi hata verirse eksik kareler tek işçiyle tamamlanır (`render_spec`).
- `fabrika.yml`'e dokunulmadı; Actions'ta varsayılan 4 işçi devreye girer.

> ⚠️ İşçiler `multiprocessing` ile değil `python -m fabrika.render_scenes --worker` alt süreciyle başlar. İlk denemede
> `multiprocessing` (spawn) çağıran betiğin `__main__`'ini yeniden yükledi ve `__main__` koruması olmayan betikte
> hata verdi (yedek yol bunu yakaladı). Alt süreç yöntemi bu sınıfı ortadan kaldırır.

> ⚠️ mp4 bayt özeti iki render arasında aynı çıkmaz: libx264 aynı JPEG karelerden iki kez kodlandığında bile farklı dosya
> üretti (ortalama kare farkı <= 0.4/255). Karşılaştırmayı kodlanmış videoda değil JPEG karelerde yapın.

### Ölçümler (bu sandbox, 8 vCPU; Actions 4 vCPU olduğundan kazanç orada daha düşük olabilir)
| Spec | 1 işçi | 4 işçi | Hızlanma |
|---|---|---|---|
| example_spec, süreler yarıya (184 kare, 2B) | 97.4 sn | 39.3 sn | 2.5x |
| 2 sahnelik 3B (150 kare) | 25.2 sn | 16.5 sn | 1.5x |

Bu ölçümler toplam süreyi (render + ffmpeg kodlama + başlangıç) içerir; sabit maliyetler kısa örneklerde oranı düşürür.
Uzun videoda (1253 kare) kazancın 2-3x civarı olması beklenir, Actions'ta doğrulanmadı. Not: swiftshader zaten çok
iş parçacıklı; 4 vCPU'da işçi sayısının 2 ya da 3 olması daha iyi çıkabilir, ilk Actions çalışmasında `phase render`
süresine bakıp `FABRIKA_RENDER_WORKERS` ayarlanmalı.

### Test sonuçları
- `../venv/bin/python -m pytest -q`: 19 geçti (3'ü yeni: `tests/test_frame_split.py`).
- `python -m py_compile fabrika/render_scenes.py fabrika/frame_split.py tests/test_frame_split.py`: geçti.
- Geçersiz `FABRIKA_RENDER_WORKERS=abc` ile render çalıştı (varsayılana düştü).

### Araştırmadan öneriler (Serhat onayı gerekenler işaretli)
- **[Serhat onayı gerekir]** YPP/Shorts eşikleri 1 Şubat 2027'de yükseliyor (rapor, doğrulanmamış ikincil kaynak): kanal YPP'de değilse başvuru zamanlaması kararı.
- **[Serhat onayı gerekir]** Yedek TTS için açık ağırlıklı model denemesi (Kokoro, Piper, Qwen3-TTS); Türkçe kalitesi test edilmeli, yeni bağımlılık/maliyet getirebilir.
- Yeniden yüklenen/benzer içerikte erişim düşüşü: seri üretimde sahne ve anlatım çeşitliliği korunmalı (kod değişikliği gerekmedi).
- Video üretim API'leri (Wan 3.0, Kling 4.0, Veo 3.1 Lite): **[Serhat onayı gerekir]** (yeni ücretli servis/anahtar); denenmedi.
- Araştırma yöntem notu: Gemini search kotası dolu (429), rapor Claude CLI WebSearch ile yapıldı; bulgular resmî changelog'dan teyit edilmeli.

### Actions notları
- `actions/checkout@v4`, `setup-python@v5`, `cache@v4` Node 20 kullanıyor, Node 24'e zorlanıyor: **[Serhat onayı gerekir / ayrı küçük PR]** sürüm yükseltmesi (bu gün workflow'a dokunulmadı).
- Render ~26 dk ile `generate` 32 dk; timeout 40 dk. Paralel render bu payı genişletmeyi hedefler.
- Claude CLI ilk denemede boş çıktıyla düştü, yeniden deneme başardı (izlemeye değer).
- Kalite kapısı bir fikri 4/10 ile reddetti: beklenen davranış.

## 2026-11-24 (gerçekçi çizim)

### Ne yapıldı
Blueprint çizici kodla daha fotoğrafik hale getirildi (ücretli video API'si, yeni anahtar/hesap yok): `look` = `realistic` (varsayılan) veya `classic`.
Gerçekçi: ana+dolgu+kenar ışığı ve renk tonlu `shadeR`, ışık yönüne yumuşak/temas gölgesi, taş/toprak/metal desenleri, yarı çözünürlükten üretilmiş
yumuşak arka plan (sahte alan derinliği) + paralaks, yumuşatılmış kamera ve Ken Burns, kart gölgeleri, `post` ton ayarı/vinyet/gren.
`classic` eski çizimi korur. Sıra: `FABRIKA_LOOK` > `spec.look` > `brand.theme.look` > `realistic` (`fabrika/look.py`, `tests/test_look.py`).
Fotoğraf (Wikimedia) yardımcısı bu turda eklenmedi.

### Süre
Aynı tuzak: ağır tuval işleri. Ölçümle ilk sürüm kare başına ~+%45 idi; ton ayarı normal karışıma, grenin tek alfa çizimine, arka planın tam çözünürlüklü
önbelleğe ve gölge bulanıklığının küçültülmesiyle diyagram karelerinde classic'e yaklaştı.
Bu kutuda `example_spec` (737 kare, 30 fps, 4 işçi, ses yok): classic/önceki ana dal 271.8 sn, realistic 298.6 sn (~+%10). 40 dk Actions limiti içinde kalır.

## 2026-11-24 (fotoğraf + altyazı bandı)

### Ne yapıldı
- Ücretsiz Wikimedia Commons fotoğrafları: `fabrika/photos.py` (eski `origin/foto` dalından yalnızca Commons kısmı taşındı; `illus.py`, `imggen.py`, FLUX, Gemini, Pexels/Pixabay taşınmadı).
  s3d kartı, diagram 2B kartı, `bg_photo` arka planı, otomatik öneri, kaynakların `idea["caption"]`'a eklenmesi. Ayrıntı: [[gorseller]].
- Altyazı çakışması: sahne altyazısı ve kelime altyazısı koyu plakada, etiket/ölçü yazıları altyazı bandının üstünde; classic görünümde de geçerli.
- Gemini görsel modelleri (gemini-3.1-flash-lite-image, nano-banana, 2.5/3.1 flash-image) ücretsiz anahtarla hep HTTP 429 / limit 0 verdi ve resmî fiyat sayfasında ücretsiz katmanda yok:
  fatura açılmadı, Gemini/Imagen yedeği eklenmedi, `GEMINI_API_KEY` gerekmiyor.

### Doğrulama
- `PYTHONPATH=. ../venv/bin/python -m pytest -q`: 70 geçti (45 yeni: `tests/test_photos.py`); `py_compile` dokunulan dosyalarda geçti.
- Duman: `example_spec` t=2.5 / 11.0 / 20.0 çizildi; t=11.0'de "yük geniş alana yayılır" artık altyazı plakasının üstünde, çakışma yok (önce: `fabrika-realism-samples/round2/before_diagram.png`).
- Canlı Commons: NASA Apollo 17 "Blue Marble" ve Apollo 11 fotoğrafları kanca arka planı, s3d kartı, diyagram kartı ve fact arka planı olarak çizildi; 3 kaynak satırı üretildi.

> ⚠️ Bu kutuda `example_spec` (737 kare, 30 fps, 4 işçi, ses yok, fotoğraf yok): önceki realistic 298.6 sn, bu tur (altyazı bandı + biraz küçültülmüş diyagram) 259.5 sn. Fotoğraflı sahnelerde kare başı ek maliyet yaklaşık +30–70 ms (bkz. [[gorseller]]).
> ⚠️ Fotoğraf yoksa ya da ağ kapalıysa video öncekiyle aynı çizilir; kaynak bloğu yalnızca gerçekten alınan fotoğraflar için eklenir. Telegram önizlemesi caption'ı 1000 karaktere kırpar, kaynak satırları orada görünmeyebilir (YouTube açıklaması tam alır).

## 2026-11-24 — Çakışmasız yerleşim ve otomatik kadraj (dal `gelisim/yerlesim`)

### Ne yapıldı
- Kahraman nesne otomatik kadraja oturur (`frameHero`); etiket/altyazı/başlık/Prizma çakışmaz (`LAY`, `freeSpot`, `placeMascot`, `occMask`). Ayrıntı: [[3d-motor]], [[maskot]].

### Neden
- Öz-puanlar 5-6'da takılıydı; eleştirmenin tekrarlayan şikâyetleri üst üste binen yazılar ve küçük/kenarda kalan ana nesneydi.

### Doğrulama
- Yerel kareler: Satürn (kamera z=40, eskiden nokta kadar) artık ekranın ~%40'ı; Mars+Phobos etiketleri ayrık; balast diyagramında Prizma boş köşede.

## 2026-11-27 — Öz puan 5 → 7: denetim döngüsü ve yönetmen senaryosu (dal `gelisim/kesim`)

- Elle yazılan Satürn senaryosu 5 turda 6,5,6,6,6 → 7/10 aldı; şimdi senaristin örneği (`fabrika/ornek_senaryo.json`).
- Puanı kaldıranlar (sırayla): çekim bölme (`fabrika/shots.py`), kanca yazısının nesnenin altına inmesi, 3D kapanış, kahramanın ekranın ortasında ve büyük olması,
  Flux'ın çizemediği sahnelerin (buz dolu havuz, halkasız Satürn) 3D efektle değiştirilmesi (`ringFade`), halkaların kadraj içinde kalması.
- Öz denetim artık 3 tura kadar düzelt → yeniden puanla çalışır (`fabrika/video.py`); puan düzeltilmiş hâle aittir. Ayrıntı: [[3d-motor]], [[illustrasyonlar]].

> ⚠️ Flux schnell "olimpik havuz", "stadyum" gibi isteklerde bozuk yazı/logo üretir ve "halkasız Satürn"ü çizemez (hep halka ekler). Böyle sahneler illus yerine 3D ile gösterilmeli.

> ⚠️ Denetçi aynı içeriğe ±1 puan oynar; tek ölçüme güvenme, turların listesine (`öz puan turları`) bak.

## 2026-11-28 — Seslendirme metin normalleştirme (dal `gelisim/2026-11-28`)

Kaynak kod: `fabrika/tts_clean.py`, `fabrika/tts.py:30`, `tests/test_tts_clean.py`.

### Ne yapıldı
- `tts.clean` mevcut birim kurallarının kaçırdığı yazımlar TTS'e bozuk gidiyordu (ölçüm, yerel): `120 km/h` → "kilometre/h", `25 °F` → "dereceF", `1.000.000` ve `384.400` olduğu gibi (Gemini/edge sesi nokta ya da yanlış sayı okuyabilir), `5 $`/`€`, `m/s²`, `5,97×10²⁴ kg`, `GB/GHz`, `mph`, `AU` okunmuyordu.
- Saf yardımcı `fabrika/tts_clean.py` (`normalize`) mevcut kurallardan ÖNCE çalışır; eski kurallar ve `km/sa` davranışı aynen duruyor.
- Geri dönüş: `FABRIKA_TTS_CLEAN=0` eski metni üretir (doğrulandı).

### Neden
- Seslendirme yanlış okununca izleyici tutma düşer; değişiklik ücretsiz, ek süre/maliyet yok (yalnız regex; `tts` evresi son ölçümde 10.9 sn).

### Doğrulama
- `pytest -q`: 120 geçti (5 yeni: `tests/test_tts_clean.py`); `py_compile` geçti.
- Ağsız kuru çalıştırma: `clean('Mars 25 °F, 120 km/h, 1.000.000 $, 3,5 km')` yeni: "25 derece Fahrenheit, 120 kilometre bölü saat, 1000000 dolar, 3 virgül 5 kilometre."; `FABRIKA_TTS_CLEAN=0` ile eski çıktı.

> ⚠️ Binlik noktası yalnızca 3'lü gruplarda (`1.000`, `384.400`) kaldırılır; `3.5` gibi ondalık nokta bozulmaz. `1.500` sürüm/bölüm numarası olarak geçerse sayı gibi okunur.

### Araştırmadan çıkanlar
- `pull_request_target` public repoda 2 Aralık 2026'da engellenecek (rapor, doğrulanmamış): `.github` içinde `pull_request_target`/`pull_request` kullanımı YOK (grep), workflow'lar etkilenmez; işlem gerekmez.
- Seedream 5.5 şeffaf katman / FLUX 3 Video / Seedance 2.5 Flash / Lyria 3: **[Serhat onayı gerekir]** yeni ücretli servis ve anahtar; denenmedi. Statik katmanları önbelleğe alma fikri render süresine yarayabilir ama `engine.html`/`video.py` başka dalda (`gelisim/kesim`) işlendiği için dokunulmadı.
- Shorts seri/sezon özelliği: API erişimi doğrulanmadı, muhtemelen elle.

### Actions notları (salt okuma, `gh run list/view`)
- 27 Kas `gelisim/kesim` test render'ları 5–11 dk; `gelisim/birlesik` 10 dk 48 sn: render evresi 480.8 sn, tts 10.9 sn, fact_check 16.8 sn, self_review 20.9 sn → süreyi render belirliyor.
- Aynı çalışmada kalite kontrol 2 zorunlu uyarı verdi (`saniye_hareket` %97 ama ort=5.9<10; `cekim_suresi` ort. 5.22 sn, hedef 2–5): çekim bölme `gelisim/kesim` dalında ele alınıyor.
- 28 Kas 01:26 UTC `main` zamanlı çalışma 32 sn (yeni üretim yok), başarılı.
- Node 20 → 24 uyarısı sürüyor (`checkout@v4`, `setup-python@v5`, `cache@v4`): **[Serhat onayı gerekir]** workflow sürüm yükseltmesi, bu gün dokunulmadı.

## 2026-11-29 — Seslendirme normalleştirme ikinci tur (dal `gelisim/2026-11-29`, yalnızca yerel commit)

Kaynak kod: `fabrika/tts_clean.py`, `tests/test_tts_clean.py`.

### Ne yapıldı
- Ölçüm (yerel, `tts.clean`): `-270 °C` → "-270 derece" (eksi okunmuyor), `CO₂`/`H₂O` olduğu gibi, `10x`/`5×`, `~50`, `A & B`, `60 Hz`, `8 W`, `5 µm`, `10 kg/m³` ("kilogram/m³") bozuk gidiyordu.
- `normalize` genişletildi: eksi işaretli sayı ("eksi 270"; `1969-1972`, `2-3` aralıkları bozulmaz), CO₂/H₂O/O₂/N₂/CH₄, `10x`/`5×` → "kat", `2×3` → "çarpı", `~`/`≈` → "yaklaşık", `&` → "ve", W/kW/MW/GW/kWh/Hz/µm/nm/ms, kg/m³, g/cm³.
- Geri dönüş: `FABRIKA_TTS_CLEAN=0` hepsini kapatır (doğrulandı).

### Neden
- Yanlış okunan seslendirme tutmayı düşürür; yalnız regex, ek süre/maliyet yok. Dün (28 Kas) yapılan işin devamı, tekrarı değil.

### Doğrulama
- `pytest -q`: 129 geçti (2 yeni test); `py_compile` geçti. Kuru çalıştırma: "Sıcaklık eksi 270 derece, karbondioksit 10 kat, yaklaşık 50 kilometre".

### Araştırmadan çıkanlar (rapor "sakin gün")
- HyperFrames (HeyGen, Apache 2.0): render mimarisi Fabrika'ya benzer, hız avantajı kanıtsız; yalnız referans, kod değişikliği yok. `gelisim/kesim` dalı main'e birleşmiş (fark yok); render süresi (≈480 sn) ana darboğaz, `engine.html`/`video.py` yasak listede olduğundan dokunulmadı.
- Grok Imagine Video 1.5, OpenRouter video, Ideogram 4.6, AssemblyAI-TTS-1 (Türkçe yok), LTX-2.5: **[öneri — Serhat onayı gerekir]** ücretli servis/anahtar; denenmedi.
- YouTube $20 ödeme eşiği testi: rastgele seçim, işlem yok.
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-11-30 — Kare yakalamada CDP (dal `gelisim/2026-11-30`)

Kaynak kod: `fabrika/shot_mode.py`, `fabrika/render_scenes.py` (`_shot`), `tests/test_shot_mode.py`.

### Ne yapıldı
- Render süresini belirleyen kare başı maliyeti ölçüldü (yerel, 8 çekirdek, swiftshader, `ornek_senaryo.json`, 24 kare): Playwright `screenshot` ≈ 0.27 sn/kare, doğrudan CDP `Page.captureScreenshot` (jpeg q97, `optimizeForSpeed`) ≈ 0.22 sn/kare, `draw()` tek başına ≈ 0.17 sn. Yakalama payı yaklaşık yarı yarıya iniyor; toplam kare başı %14-23 kazanç (iki sıralamada da tekrarlandı).
- `_shot` artık CDP kullanıyor; oturum açılamaz ya da çağrı hata verirse o sayfada Playwright `screenshot`'a düşer. Aynı kalite (q97).
- Geri dönüş: `FABRIKA_SHOT=pw` eski yolu kullanır.

### Doğrulama
- Aynı kareler (10 ve 60) iki yolla çizildi: piksel farkı 0 (tam eşit). `pytest -q`: 139 geçti (4 yeni); `py_compile` geçti.
- Tam uzunlukta render süresi bu ortamda ölçülmedi (≈480 sn render evresine %14-23 uygulanırsa tahmini kazanç; ölçülmüş değil).

### Actions notları (`gh run list -L 30`)
- 28-29 Kas: tüm `fabrika` çalışmaları başarılı; üretim çalışmaları 7.8-13 dk, yoklama çalışmaları 24-47 sn. Başarısız çalışma yok.
- Tek istisna: 28 Kas 16:08 `radar` iptal edildi (1 dk 26 sn, `--log-failed` boş; elle iptal ya da eşzamanlılık iptali gibi görünüyor). İşlem yok.
- Açık PR'lar: #30 (fragman A/B; `fabrika/main.py`, `ideas.py`, `analytics.py`, `channels.yaml`), #6 (yt-comment-scope). Çakışma yok, dokunulmadı.

### Araştırmadan çıkanlar
- Chrome Headless Shell (Remotion önerisi): olası ek hız; runner'da yeni ikili kurulumu workflow değişikliği gerektirir **[öneri — Serhat onayı gerekir]**; bugünkü CDP işi ona dokunmadan yakalama yükünü azaltıyor.
- Nano Banana 2.1 / Genie 4 / Suno Visuals / qwen-audio: ücretli servis ya da anahtar **[Serhat onayı gerekir]**; kod Cloudflare FLUX kullanıyor, Gemini görsel modeli çağırmıyor (kapanış uyarısı Fabrika'yı etkilemiyor, grep ile doğrulanmadı tam kapsamlı).
- YouTube "tekrarlı içerik" riski: görsel/anlatım çeşitliliği (günlük tema, `look`) bu yönde; yeni işlem yok.
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-12-01 — Öz denetimde durağanlık durdurması (dal `gelisim/2026-12-01`)

Kaynak kod: `fabrika/review_stall.py`, `fabrika/video.py` (`_render_blueprint`), `tests/test_review_stall.py`.

### Ne yapıldı
- Actions kayıtlarında (30 Kas) öz denetim turları puanı yükseltmeden tekrarlanıyor: `[5, 5, 5]` (3 tur, ~70 sn) ve `[6, 6]`. Her ek tur ~8-26 sn LLM + önizleme + olası illüstrasyon üretimi demek.
- Yeni saf yardımcı `review_stall.stalled`: en az 2 puan var ve sonuncu öncekinden yüksek değilse kalan turlar atlanır (son turun düzeltmesi uygulanır, `score_not` yazılır). Puan yükseliyorsa davranış aynı.
- Geri dönüş: `FABRIKA_REVIEW_STALL=0` eski davranış (hep `review_rounds` tur).

### Doğrulama
- `pytest -q`: 147 geçti (2 yeni); `py_compile` geçti. Tam üretim koşusu ağsız yapılamadı; tasarruf ölçülmedi, yalnız kayıtlardan tahmin (durağan çalışmada 1 tur ≈ 20-25 sn + illüstrasyon).

> ⚠️ Denetçi ±1 oynar; "5→5" bazen gürültüdür. Eşik bilerek yalnızca "yükselmedi"; gerekirse `review_rounds` ile birlikte ayarlanır.

### Actions notları (`gh run list -L 30`)
- 29-30 Kas: 30 çalışmanın hepsi başarılı; yoklama 25-41 sn, üretim 5.5-15 dk. En uzun: 30 Kas 12:00 14 dk 53 sn (render 225 sn; idea sonrası ~4 dk illüstrasyon/önizleme boşluğu ilk bakışta FLUX bekleme). 11:30 çalışmada render 349 sn (741 kare, 4 işçi).
- Kalite kontrol zorunlu başarısızlıkları sürüyor: `saniye_hareket` (ort 7.5-9.3 < 10), bir çalışmada `merak_dongusu`; `ses_vurus` uyarısı 0.28-0.32/sn (hedef 1.5). Bu dosyalara (engine/müzik) bugün dokunulmadı; sonraki gün adayı.
- Açık PR: #6 (`youtube-auth.yml`, `yt_auth.py`, `kanal-analizi.md`); çakışma yok.

### Araştırmadan çıkanlar
- Playwright WebP ekran görüntüsü: yakalama zaten CDP + JPEG q97 (30 Kas); WebP'nin ek kazancı ölçülmedi, sürüm doğrulanmadı → denenmedi, olası sonraki A/B.
- Gemini Omni 1.1 → 1.2 (3 Aralık): kodda Omni kullanımı yok (ücretli video modeli çağrılmıyor), işlem yok.
- YPP/Shorts reklam eşiği (1 Şubat 2027), Runway Praxis-1: bilgi/izleme; **[öneri — Serhat onayı gerekir]** strateji kararı.
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-12-02 — Yavaş görsel sağlayıcıda boşa düzeltme turunu atla (dal `gelisim/2026-12-02`)

Kaynak kod: `fabrika/review_stall.py` (`skip_fix`, `pending_images`), `fabrika/imggen.py` (`slow`), `fabrika/video.py` (`_render_blueprint`), `tests/test_review_stall.py`.

### Ne yapıldı
- Ölçüm (`gh run view 46622253143 --log`, 1 Ara 10:00, toplam 35 dk 32 sn): Cloudflare günlük kotası bitince (HTTP 429) tüm illüstrasyonlar Pollinations'tan geliyor; anonim sınır yüzünden görsel başına ~53 sn. 10 görsel ≈ 9 dk, ardından 1. düzeltme turu ≈ 8 dk, 2. tur ≈ 9 dk (503 yeniden denemeleriyle); puanlar `[5, 5]`. Render yalnızca 339 sn, yani sürenin çoğu görsel beklemesi.
- Dünkü durağanlık durdurması (`review_stall.stalled`) 2. puandan sonra devreye giriyor ama o turun düzeltmesi (≈ 8 dk görsel) yine uygulanıyordu. Yeni kural: görsel yolu yavaşsa (`imggen.slow()`: Cloudflare yok/kota bitti, Pollinations açık), puan yükselmediyse ve düzeltme ≥ 2 yeni illüstrasyon gerektiriyorsa düzeltme uygulanmaz; puan zaten uygulanan sürüme aittir. Hızlı sağlayıcıda ya da metin düzeltmelerinde davranış aynı.
- Geri dönüş: `FABRIKA_REVIEW_SLOW=0` eski davranış.

### Doğrulama
- `pytest -q`: 159 geçti (4 yeni); `py_compile` geçti. Tam üretim ağsız çalıştırılamadı; kazanç yalnız kayıttan tahmin (bu koşuda ≈ 8 dk), ölçülmüş değil.
- Denenmedi: Pollinations bekleme süresini istek başlangıcından saymak (~6 sn/görsel kazanç); sunucu tarafı sınırı bilinmiyor, HTTP 402 riski → ağsız doğrulanamaz.

### Actions notları (`gh run list -L 30`)
- 30 Kas-1 Ara: 30 çalışmanın hepsi başarılı. Yoklama 26-69 sn; üretim 7.8-12 dk, iki uzun: 1 Ara 10:00 35 dk 32 sn (yukarıdaki), 16:33 `uzun` adımı 26 dk 6 sn (senaryo 2 dk, görseller 15 dk: 12 AI görsel sıralı Pollinations ≈ 53-110 sn/görsel + bulunamayan Wikimedia aramaları; bölüm montajı ≈ 5 dk, 7:54 video, 77 MB).
- Kalite kontrol 10:00 koşusunda `saniye_hareket` (ort 6.7 < 10) ve `merak_dongusu` zorunlu başarısız, `ses_vurus` 0.18/sn uyarı; engine/müzik bugün değişmedi.
- Başarısız/iptal çalışma yok. Açık PR: #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`); çakışma yok.

### Araştırmadan çıkanlar
- GitHub Actions `cache-mode` (GA): Playwright/Chromium önbelleğinde güvenlik kontrolü; workflow değişikliği **[öneri — Serhat onayı gerekir]**, render süresine etkisi yok.
- TikTok Content Posting API fotoğraf karuseli: yeni platform/hesap/anahtar **[öneri — Serhat onayı gerekir]**.
- YouTube "View" tanımı değişti (Engaged View gelire bağlı): `fabrika/analytics` izlenme yerine tutma oranına bakabilir; strateji kararı **[Serhat onayı gerekir]**, bugün kod değişmedi.
- `batchGetStats`: kota tasarrufu için olası sonraki gün işi (rapordaki kaynak doğrulanmadı).
- Open TTS Leaderboard / Breeze TTS 2 (ağırlıklar ticari kullanıma kapalı): kullanılamaz; bilgi.
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.
- Öneri (para gerektirir, **Serhat onayı gerekir**): Cloudflare kotası (10.000 neuron/gün) Shorts + uzun video arasında bitiyor; ücretli plan ya da ikinci ücretsiz hesap görsel beklemesini (~25 dk/koşu) ortadan kaldırır.

## 2026-12-03 — Yavaş görsel sağlayıcıda kalite kapısı toleransı (dal `gelisim/2026-12-03`)

Kaynak kod: `fabrika/review_stall.py` (`needs_retry`, `gate_enabled`), `fabrika/video.py` (`LowScore` kararı), `tests/test_review_stall.py`.

### Ne yapıldı
- Ölçüm (`gh run view 46871914059 --log`, 2 Ara 11:30, 34 dk 32 sn): Cloudflare kotası bitik, görseller Pollinations'tan (~51 sn/görsel). İlk fikir 4/10 aldı (`[4, 4]`), "kalite kapısı: 4/10 < hedef 5/10 -> yeni fikir" ile tüm video yeniden kuruldu: ~12 görsel + 2 denetim ≈ 15 dk ek süre; sonuç yalnız 5/10 (`[5, 5]`). Denetçi ±1 oynadığından 4→5 kazancı gürültü sınırında. 11:00 çalışması (23 dk) da aynı örüntüde ([5,5], hedef 6).
- Yeni saf yardımcı `review_stall.needs_retry`: yavaş görsel yolunda yalnız 1 puanlık açık (ve puan >= 4) tolere edilir, yeni fikir denenmez; 2+ puan açıkta ya da puan <= 3 ise eski gibi yeni fikir. Hızlı sağlayıcıda davranış aynı.
- Geri dönüş: `FABRIKA_GATE_SLOW=0` eski davranış.

### Doğrulama
- `pytest -q`: 160 geçti (1 yeni); `py_compile` geçti. Tam üretim ağsız çalıştırılamadı; kazanç yalnız kayıttan tahmin (~15 dk/yavaş koşu), ölçülmedi. Risk: yavaş günlerde 1 puan daha düşük videolar çıkabilir (vitrin için `score>=6` kapısı ayrı ve değişmedi).

### Actions notları (`gh run list -L 30`)
- 1-2 Ara: 30 çalışmanın hepsi başarılı; yoklama 26-69 sn, üretim 6-12 dk, uzunlar: 2 Ara 11:30 34 dk 32 sn, 11:00 23 dk 25 sn (ikisi de Cloudflare 429 + Pollinations; 11:00'de ayrıca claude CLI fikir üretimi 1. denemede boş döndü, ~1 dk kayıp, yeniden deneme çalıştı), 1 Ara 16:33 `uzun` 26 dk. Başarısız/iptal yok.
- Pollinations 503 ("Classic API is at its limit") 11:00'de bir görselde ~3 dk beklemeye yol açtı.
- Açık PR: yalnız #6 (yt-comment-scope); çakışma yok.

### Araştırmadan çıkanlar (rapor 3 Ara: yeni doğrulanmış gelişme yok)
- Actions dolar bazlı ortak kota havuzu iddiası (doğrulanmadı): 25-35 dk'lık yavaş görsel koşuları faturalanıyorsa maliyet **[Serhat'ın fatura ekranını kontrol etmesi gerekir]**.
- Shorts özgünlük önceliği, YPP rakam çelişkisi, Kandinsky 6.0/Luma Ray3.2/Phonon (Türkçe doğrulanmadı): bilgi; **[öneri — Serhat onayı gerekir]** yalnız strateji/ücretli servis tarafı.
- Actions kullanım CSV'sine `user_id` sütunu, ARM32 bitişi: Fabrika etkilenmiyor.
- Öneri (para gerektirir, **Serhat onayı gerekir**): Cloudflare ücretli plan ya da ikinci ücretsiz hesap; asıl süre kaybı görsel beklemesi.
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-12-04 — Çalışma kayıtları incelemesi, kod değişikliği yok (dal `gelisim/2026-12-04`)

### Ne denendi / neden kod değişmedi
- Aday: kalite kontrolde sürekli başarısız `saniye_hareket` / `ilk_kare_hareket` / `merak_dongusu` (zorunlu). 3 Ara 11:00 koşusu: ilk1s=4.1, ort=5.1 (eşik 10); 12:30 koşusu: ilk1s=1.8, ort=4.3, `kamera_hareketi` de başarısız (min YDIF 1.29). Render süresi 97-112 sn, yani darboğaz render değil.
- Neden: illüstrasyon sahnelerinde (`engine.html` ~satır 668) Ken Burns yalnızca %4-16 yavaş yakınlaşma; durağan AI görselinde YDIF düşük kalıyor. Hareketi artırmak (ör. kinetik `zoom`/`salinim` ya da illüstrasyon kayması) görsel kaliteyi ve ritim profillerini (`standartlar.RITIMLER`) etkiler; ağsız ortamda render ile ölçülemediği için körlemesine değiştirilmedi. **Sonraki gün adayı:** illüstrasyon sahnesine hafif parallax/ışık tozu hızı artışı, `FABRIKA_*` anahtarıyla, önce bir örnek render ölçümüyle.

### Actions notları (`gh run list -L 30`, 2-3 Ara)
- `fabrika` çalışmaları başarılı; üretim koşuları: 3 Ara 10:00 6 dk 36 sn, 10:30 12 dk 45 sn, 11:00 33 dk 29 sn, 12:00 22 dk 45 sn, 12:30 25 dk 18 sn (hepsi Cloudflare 429 + Pollinations; render yalnızca ~100 sn). 11:00: puanlar `[4, 4]` sonra `[5, 5]`, düzeltme atlama kuralı çalıştı ("3 yeni görsel yavaş sağlayıcıda... atlandı") ama kalite kapısı hedefi 6 olduğundan yine yeni fikir denendi (~15 dk). 12:30: `[3, 4, 6]`, Pollinations 503.
- 12:35 `schedule` çalışması iptal (18 dk 35 sn): `concurrency: fabrika` ile bekleyen/iptal; başarısız adım yok, beklenen davranış.
- `youtube-auth`: 4 başarısız çalışma (3 Ara 12:01, 11:01, 13:16, 13:32); günlük: `oauth2.googleapis.com/device/code` 401 `invalid_client` ("Invalid client type") — OAuth istemci türü cihaz akışına uygun değil. Sonraki çalışmalar başarılı (kod değişimi/log PR #42-43 ile ele alındı). Ek işlem yok.
- Açık PR: yalnız #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`); çakışma yok, dokunulmadı.

### Araştırmadan çıkanlar (rapor 4 Ara: son 48 saatte doğrulanmış yeni gelişme yok)
- Gemini 3.8 Flash TTS GA (Eylül 2026) + Voices endpoint'i: Fabrika zaten Gemini TTS zincirini kullanıyor; Voices endpoint'i ses tutarlılığı için sonraki gün incelemesi, yeni anahtar gerekmez.
- Nano Banana 2.1 GA, Gemini 4 Argon, LTX-2.3 (Fast): yeni ücretli servis/model anahtarı **[öneri — Serhat onayı gerekir]**; tarihler rapordaki kaynakta belirsiz.
- MagpieTTS v2607: NVIDIA Open Model License, ticari koşul belirsiz; kullanılmadı.
- Claude Code v2.1.33x: kayıtta 2.1.335 çalışıyor; bilgi.
- Playwright/Chromium: render hızı için yeni çözüm yok.
- Öneri (para gerektirir, **Serhat onayı gerekir**): Cloudflare ücretli plan ya da ikinci ücretsiz hesap; süre kaybının ana nedeni görsel beklemesi (koşu başına 15-25 dk).
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-12-05 — Gemini sesi, cümle arası sessizlik yokken atılmasın (dal `gelisim/2026-12-05`)

Kaynak kod: `fabrika/tts.py` (`_cuts_from_silence`, `proportional_cut`, `cut_fallback_enabled`), `tests/test_tts_cuts.py`.

### Ne yapıldı
- Ölçüm (`gh run view 47316588394 --log`, 4 Ara 10:30): "Gemini seslendirme olmadı (RuntimeError: cümle araları bulunamadı), edge-tts deneniyor". Gemini konuşması sahne sayısından az duraklama içerince sahne sınırı bulunamıyor ve kaliteli Gemini sesi tamamen edge-tts ile değişiyordu.
- Yeni saf yardımcı `proportional_cut`: sessizlik yoksa kesim, metin uzunluğundan gelen beklenen ana konur (önceki kesimden >= 0.4 sn, sondan >= 0.4 sn içeride). Ses kesilmez, yalnız görsel geçiş zamanı etkilenir. Sığmazsa eski gibi hata, yani edge-tts yedeği.
- Geri dönüş: `FABRIKA_TTS_CUT_FALLBACK=0` eski davranış.

### Doğrulama
- `pytest -q`: 173 geçti (6 yeni); `py_compile` geçti. Gerçek Gemini sesiyle ağsız doğrulanamadı; risk: kesim bir kelimenin ortasına denk gelebilir (görsel geçiş sesle ~0.5 sn kayabilir). Etki yalnız bu hata yolunda.

### Actions notları (`gh run list -L 30`, 3-5 Ara)
- 30 çalışmanın hepsi başarılı. Üretim: 4 Ara 10:00 22 dk 56 sn, 10:30 24 dk 59 sn (Cloudflare 429 + Pollinations ~52 sn/görsel), 11:00 7 dk 56 sn, 11:30 9 dk 16 sn; diğerleri 29-70 sn (yoklama).
- Aday ama uygulanmadı: yavaş sağlayıcıda 1. tur düzeltmesi (3-4 görsel, ~6-8 dk) iki koşuda da puanı yükseltmedi ([4, 4], [4, 4]). Düzeltmeyi atlamak yayına düzeltilmemiş videoyu sokar; kalite etkisi ölçülemediği için denenmedi. Olası sonraki gün: yavaş yolda düzeltilen görsel sayısını sınırlamak.
- 10:00 koşusunda `kapak karesi çıkarılamadı (ffprobe yok)` görüldü; PR #47 ile zaten düzeltildi.
- Kalite kontrol hâlâ `saniye_hareket` (ort 3.5-5.8 < 10), `cekim_suresi`/`merak_dongusu` zorunlu başarısız; engine'e dokunulmadı (bkz. 4 Ara).
- Açık PR: yalnız #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`); çakışma yok.

### Araştırmadan çıkanlar (rapor 5 Ara: az doğrulanmış gelişme)
- Shorts küçük resmi değiştirilebilir (tek ikincil kaynak): API desteği doğrulanmadı; kod değişmedi, A/B **[öneri — Serhat onayı gerekir]** (kanal ayarı).
- Gemini Interactions API konuşma ortası güncelleme (preview): maliyet potansiyeli, preview olduğundan denenmedi.
- Qwen4-35B-A3B, Molmo 3 (açık ağırlık): kalite kontrol için aday; yerel çalıştırma Actions'ta ağır, yeni servis gerekmez ama değerlendirme **[Serhat onayı gerekir]**.
- Whisper/Parakeet kıyası İngilizce; Türkçe için geçersiz. GitHub OAuth `#` kuralı: etkisi yok.
- Öneri (para gerektirir, **Serhat onayı gerekir**): Cloudflare ücretli plan ya da ikinci ücretsiz hesap (koşu başına 15-25 dk görsel beklemesi).
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.

## 2026-12-06 — Çalışma kayıtları incelemesi, kod değişikliği yok (dal `gelisim/2026-12-06`)

### Ne denendi / neden kod değişmedi
- Aday 1: yavaş görsel yolunda (Cloudflare günlük kota bitti, Pollinations ~47 sn/görsel) kalite kapısı eşiği. 5 Ara 11:00 koşusu (`47512233466`, 21 dk 23 sn): puan turları `[5, 4]`, düzeltme atlandı; kapı `4/10 < 6/10` ile yeni fikir başlattı (~10 dk). Mevcut `needs_retry` yalnız 1 puanlık açığı tolere ediyor; 2 puanlık açıkta yeni fikir deneniyor. Eşiği gevşetmek yayın kalitesini düşürür; yeni fikrin kazancı iki yönde gözlendi (2 Ara 4→5, 3 Ara 3→6), bu yüzden ölçüm olmadan değiştirilmedi.
- Aday 2: Pollinations 503/hata durumunda sabit 47 sn bekleyen 3 deneme döngüsü (`fabrika/imggen.py`). Kısaltmak anonim hız sınırında (HTTP 402) daha çok hataya yol açabilir; ağsız doğrulanamadı.
- Kod ve test değişmedi.

### Actions notları (`gh run list -L 30`, 4-6 Ara)
- 30 çalışmanın hepsi başarılı; başarısız/iptal yok. Yoklama çalışmaları 26-62 sn. Üretim: 5 Ara 10:00 7 dk 18 sn, 10:30 7 dk 38 sn, 11:00 21 dk 23 sn, 11:30 7 dk 48 sn, 12:00 6 dk 4 sn.
- 11:00 koşusu: Cloudflare 429 (günlük 10.000 nöron bitti) -> 6 görsel Pollinations ile ~6 dk 26 sn; puan `[5, 4]`, düzeltme atlandı, yeni fikir `[5, 6, 5]`, 2. turda yine atlama kuralı çalıştı.
- `pull_request_target` workflow'larda kullanılmıyor (grep boş): GitHub zorlamasından etkilenmiyoruz.
- Açık PR: yalnız #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`); çakışma yok, dokunulmadı.

### Araştırmadan çıkanlar (rapor 6 Ara: yeni doğrulanmış gelişme yok)
- Shorts mute düğmesi (tek ikincil kaynak): altyazı zaten sesten bağımsız; eylem yok. Küçük resim A/B **[öneri — Serhat onayı gerekir]**.
- ARM32 runner bitişi (8 Ara): Fabrika x64 kullanıyor, etkilenmiyor.
- Yeni video/görsel modeli yok; pyvideotrans / Subtitle Edit yalnız aday.
- Öneri (para gerektirir, **Serhat onayı gerekir**): Cloudflare ücretli plan ya da ikinci ücretsiz hesap (koşu başına 10-15 dk görsel beklemesi).
- Node 20 → 24 workflow uyarısı hâlâ **[Serhat onayı gerekir]**.
- Sonraki gün adayı: yavaş yolda 2 puanlık kapı açığında yeni fikir yerine yalnız en zayıf 1-2 sahneyi düzeltme (ölçümle).

## 2026-12-06 (akşam) — İzlenme düşüşünün kök nedeni: anlatım kalıbı dönüşü donmuştu

**Bulgu (`perf_table` adımıyla, YouTube Analytics verisi):**

| | 28–30 Kasım | 1–5 Aralık |
|---|---|---|
| Kaydırmadan izleyen (`engagedViews/views`) | çoğunlukla %38–51 | çoğunlukla %23–37 |
| Ortalama izlenme | ~1.270 | ~615 |

- Anlatım kalıbı `FORMATS[len(history) % 8]` ile seçiliyordu; `history` 80 başlıkla sınırlı olduğu için 80. videodan sonra indeks
  dondu: 1–5 Aralık'ta 22 videonun 18'i `YA ŞÖYLE OLSAYDI`, başlıkların çoğu "Ya ..." ile başladı.
- Aynı dönemde başka kalıpla çıkanlar iyi gitti: yıldırım 1.360, altın balık 1.021 (%43), Titanik 1.030 (%43).
- Aynı gün (1 Ara) başka değişiklikler de girdi (yayın saatleri, görselli kanca); düşüşün payı ayrıştırılamadı. 9 Aralık'ta yeniden ölçülecek.

> ⚠️ Dönüşümlü seçimlerde `len(history)` KULLANMA: `history` kırpılıyor (80/50). Sıradaki değeri son kayıttan türet
> (`ideas.next_format`, `ideas.title_pattern`). `tests/test_titles.py::test_format_rotation_does_not_freeze_at_80` bunu denetler.

**Aynı gün yapılanlar:**
- Başlık kalıbı dönüşü (efsane yıkma / cevabı şaşırtan soru / beklenmedik gerçek / varsayım); üç videoda en fazla bir "Ya ..." başlığı.
- Görsel sahnelerde hareket: geniş zoom, sahne ortasında yakın plan kesmesi, el kamerası salınımı; kancada ilk 0,6 sn geri çekilme.
- Kamera sarsıntısının köşede bıraktığı siyah şerit düzeltildi (ölçek dönme+kaymaya göre).
- Görsel tarifinden marka adları temizlenir (`imggen.clean`): "National Geographic" ifadesi görsele logo olarak basılmıştı.
- Düşük puanlı (yayınlanmayan) video günlük kotadan sayılmaz (`main.made_today`, günde en fazla 2 telafi).
- Gezegen içermeyen 3D sahne ilk denemede reddedilir (`ideas.primitive_scenes`).
- `youtube-auth` bağlantı akışı yapıştırılan adresi 9 dk bekler ve anında işler (`yt_auth.wait_code`).

**Önceki günlerden kalıcı notlar:**
- Maskot A/B (1–3 Ara, 15 video): fark yok (592 vs 675 ortalama), maskot kaldı.
- Aynı dakikada yüklenen videolardan biri neredeyse hiç dağıtılmıyor (29 Kas, 3 Ara); yayın saatleri güne yayılı kalmalı.

> ⚠️ Yayın saatleri (`publish_slots`) tetikleyicinin çalıştığı 13:00–20:30 TR penceresinin dışına taşamaz; 22:00 slotu hiç yayınlanmadı.

> ⚠️ Shorts kapağı (`publish_yt.set_cover`) kanal telefonla doğrulanana kadar 403 verir; yayın işinde sistem ffmpeg'i yoktur, gömülü
> `imageio-ffmpeg` kullanılır.

## 2026-12-07 — Ses düzeltme geçişinde tepe sınırı gevşetildi (dal `gelisim/2026-12-07`)

### Ne denendi / neden
- Çalışma kayıtlarında (6 Ara 10:00–12:30 dört üretim) `lufs` denetimi her seferinde **-14.6 LUFS** ile başarısız (eşik -12±2.5; alt sınır -14.5), TP -2.9…-3.4 dBTP (eşik -1.0). Günlükte: `ses seviyesi düzeltildi: -16.38 -> -14.73 LUFS`: istenen kazanç +3.4 dB, elde edilen ~+1.6 dB. Yani `music._loudnorm_2pass` düzeltme geçişindeki `alimiter=limit=0.6` kazancı yutuyor; gerçek TP ise eşiğin 2+ dB altında.
- Değişiklik: düzeltme geçişi sınırı `fix_limit()` ile 0.6 → 0.7 (≈ -3.1 dBFS; ölçülen +1 dB aşımla TP ≈ -2 dBTP, eşik -1.0). Saf mantık `fix_gain_db` ve `fix_limit` yardımcılarına ayrıldı. **Eski yola dönüş: `FABRIKA_SES_FIX_LIMIT=0.6`.**
- Sonuç: `tests/test_ses_duzeltme.py` (3 test) dahil 187 test geçti, `py_compile` temiz. Sentetik sinyalde ilk geçiş hedefe ulaştığı için düzeltme tetiklenmedi; gerçek etki bir sonraki üretimde `lufs` satırından izlenmeli (hedef: >= -14.5, TP <= -1.0). Tutmazsa sınır 0.75'e çıkarılabilir ya da düzeltme sonrası ikinci ölçüm döngüsü eklenebilir.

### Actions notları (`gh run list -L 30`, 5-7 Ara)
- 30 çalışmanın tamamı başarılı. Üretim süreleri: 7 dk 18 sn, 8 dk, 7 dk 24 sn, 14 dk 33 sn, **30 dk 25 sn** (6 Ara 11:30).
- 30 dk'lık koşu: Cloudflare 429 (günlük kota) sonrası tamamı Pollinations (~52 sn/görsel, sağlayıcı sınırı; kodda 47 sn bekleme zaten alt sınır), 2 tur öz denetim puanları `[5, 5]`, düzeltme iki kez atlandı. Hızlandırılabilecek bir yer yok; asıl çözüm ücretli kota.
- Aynı koşularda `ilk_kare_hareket`, `saniye_hareket`, `merak_dongusu` zorunlu denetimleri sık başarısız (ör. ilk1s 3.8–5.6, eşik 8) ve `ses_vurus` hep uyarıda; bunlar sonraki günler için aday (ölçüm gerekir, bu gün dokunulmadı).
- Açık PR #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`): dokunulmadı.

### Araştırmadan çıkanlar (rapor 7 Ara)
- Seed TTS 3.0 (fiyat/erişim belirsiz) ve Qwen-Audio-3.1-TTS Plus (OpenRouter, 30 $/M karakter ≈ 0,03 $/video): yedek TTS adayı, yeni ücretli servis olduğundan **[öneri — Serhat onayı gerekir]**.
- Runner v2.338.0 Node 24: hosted runner'ı GitHub günceller, eylem yok. Self-hosted ücretlendirme ertelenmiş (ikincil kaynak), eylem yok.
- Cloudflare ücretli plan / ikinci ücretsiz hesap hâlâ **[Serhat onayı gerekir]**; Node 20 → 24 workflow uyarısı **[Serhat onayı gerekir]**.

## 2026-12-08 — Çalışma kayıtları ve araştırma incelemesi (kod değişmedi)

### Ne denendi / neden
- `gh run list -L 30` (6-7 Ara): 30 çalışmanın tamamı başarılı. 7 Ara 12:30'dan sonraki koşular 30-60 sn (üretim yok, yalnızca poll/review/publish). Üretim koşuları: 10:00 → 8 dk, 10:30 → 7 dk 43 sn, 11:00 → 5 dk 37 sn, 11:30 → 11 dk 49 sn, 12:00 → 13 dk 49 sn.
- Render evresi 180-245 sn (7 Ara 10:00/11:30/12:00); asıl süre görsel beklemesi (Cloudflare günlük kotası dolu → Pollinations). Render hızlandırması bugün gerekmedi.
- 11:30 koşusunda Cloudflare 429 sonrası bir illüstrasyon üretilemedi; öz denetim iki kez `SpecError` ile atlandı (`en az bir 'diagram' sahnesi`, `en az 3 kullanılabilir sahne`) ama video yine de üretildi (fail-open çalışıyor).
- 6 Ara akşamı eklenen hareket değişikliklerinden SONRAKİ koşularda (7 Ara 10:00-12:00) kalite kontrol hâlâ başarısız: `saniye_hareket` ort=5.2-6.8 (eşik 10; saniyelerin %44-64'ü ≥4), `ilk_kare_hareket` ilk1s=5.9 (eşik 8), `merak_dongusu` tepesiz pencere; `ses_vurus` 0.24/sn uyarı. `kamera_hareketi` geçiyor. Kalite kapısı varsayılan `warn` olduğu için üretim engellenmiyor.
- Neden kod değişmedi: `sIllus` (engine.html ~satır 665) zaten zoom + punch-in + el kamerası + ışık tozu içeriyor; YDIF 180 px'te durağan AI görsellerde doğal olarak düşük. Eşik (ort ≥10) ile gerçek sahne hareketi arasındaki uyumu ancak gerçek görselli örnek render ölçümüyle ayarlamak güvenli; ağsız ortamda yapılamadı ve eşiği gevşetmek ölçütü anlamsızlaştırır. Anlamlı ve güvenli bir değişiklik bulunmadı.
- Sonraki gün adayı: örnek bir görselli spec ile `kalite_kontrol.olc` çıktısındaki `hareket_saniye` dizisinden hangi sahnelerin <4 kaldığını bulmak; ardından yalnızca o sahne türüne `FABRIKA_*` anahtarlı ek hareket (ya da denetimin ölçek/eşik kalibrasyonu).
- Açık PR #6 (`youtube-auth.yml`, `kanal-analizi.md`, `yt_auth.py`): dokunulmadı.

### Araştırmadan çıkanlar (rapor 8 Ara)
- Alibaba HappyWan (45 sn, referanslı, düzenlenebilir video; fal'da ~$0.05-0.10/sn, 14 Ara'ya kadar %50 indirim): yeni ücretli servis, dikey oran ve ses üretimi doğrulanmadı. **[öneri — Serhat onayı gerekir]**, önce tek kısa deneme.
- Claude Code v2.1.336 (üçüncü taraf izleyici, resmi kaynakta doğrulanmadı): eylem yok; sürüm sabitliyse deneme koşusunda sınanabilir.
- YouTube özgünlük / GitHub Actions (`pull_request_target`, ARM32 bitişi): yeni eylem yok, Fabrika x64 kullanıyor.
- Hâlâ bekleyenler: Cloudflare ücretli plan / ikinci ücretsiz hesap ve Node 20 → 24 workflow uyarısı **[Serhat onayı gerekir]**.

## 2026-12-11 — "Görüntüler kötü": kök neden Claude oturumunun düşmesi (dal `fix/gorsel-claude-yedek`)

### Bulgu (Actions kayıtları)
- 10 Ara 17:21'den beri her `claude -p` çağrısı `Failed to authenticate: OAuth token revoked` ile düşüyor.
- 10 Ara akşamı: `stok seçimi yapılamadı, ilk adaylar kullanılıyor` → yapay zekâ seçimi yerine Pexels'in ilk sonucu (konuyla ilgisiz çekim; bkz. [[sinema-belgesel]] uyarısı).
- 11 Ara 10:00-12:00 (5 üretim): fikir üretimi iki denemede de düştü → yedek şablon "Rayların altındaki mühendislik": 10,4 sn, yalnız yazı, ort. hareket 0,8 (pratikte durağan). Kalite kontrol 4-5 zorunlu başarısızlık.
- Ayrıca Kazan, çöl/buzul gibi videolara `otomatik fotoğraf önerisi: Blue Marble Earth Apollo 17` eklenmişti: "Dünyanın en ..." başlığındaki "dünya" (= world) eşleşiyordu.

### Değişiklik
- `ideas._ask`: Claude (CLI ya da SDK) hata verirse aynı istek `llm_gemini.ask`'e gider (GEMINI_API_KEY, seslendirmedeki anahtar). Görsel (kontak sayfası, stok aday ızgarası) satır içi eklenir, web doğrulaması `google_search` aracıyla. Oturum hatasında `CLAUDE_DEAD` ile o çalışmada Claude bir daha denenmez. Modeller: `FABRIKA_GEMINI_TEXT_MODEL` (öne eklenir) + `gemini-flash-latest`, `gemini-2.5-flash`. **Eski yol: `FABRIKA_LLM_GEMINI=0`.**
- `photos.TOPICS`: "dunya"/"earth" yerine "dünya gezegeni", "gezegenimiz", "dünya uzaydan", "planet earth".
- Test: `tests/test_llm_gemini.py`; tüm takım 212 geçti.

> ⚠️ Kalıcı çözüm yine Claude token'ının yenilenmesi (Serhat bilgisayarında `claude setup-token` → `CLAUDE_CODE_OAUTH_TOKEN` secret). Gemini yedeği o zamana kadar üretimi ayakta tutar.
