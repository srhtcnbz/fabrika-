---
title: Günlük gelişim günlüğü
type: history
created: 2026-11-24
updated: 2026-11-25
sources:
  - code: fabrika/render_scenes.py
  - code: fabrika/frame_split.py
  - code: tests/test_frame_split.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/look.py
  - code: tests/test_look.py
  - code: fabrika/photos.py
  - code: tests/test_photos.py
verified_at: 4e61e68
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


## 2026-11-25 (render süresi ölçümü; kod değişmedi)

### Amaç ve sonuç
Actions'ta (run 45457312573, ubuntu-26.04, 2 vCPU) render 1840 sn (~31 dk), `generate` zaman aşımı 40 dk. Kare yakalama/kodlama hattında hız kazancı arandı (yalnız `fabrika/render_scenes.py`; başka dallar `engine.html`, `video.py` vb. dosyalarını değiştirdiği için onlara dokunulmadı). **Ölçüm sonucu: kalite kaybı olmadan anlamlı kazanç yok; kod değiştirilmedi.** Çalışan hat korundu.

### Ölçümler (bu kutu, `taskset -c 0,1` ile 2 çekirdek, `example_spec`, 1080x1920)
- Kare başı yaklaşık 1 sn; `draw(t)` çağrısı kendisi ~20 ms, asıl iş (yazılımsal tuval rasterleştirme) ilk okuma/yakalamada ödeniyor: `draw`+`page.screenshot(jpeg q97)` ≈ 940-1075 ms.
- Aday 1, tuvalden doğrudan `canvas.toDataURL('image/jpeg', .97)`: 932-953 ms (screenshot 978-1074 ms) -> en çok ~%5-6, gürültü sınırında; ayrıca JPEG kodlayıcı farklı olduğundan piksel farkı riski. Seçilmedi.
- Aday 2, JPEG'leri diske yazmak yerine ffmpeg'e boru: JPEG yazımı kare başı ms düzeyinde; son ffmpeg kodlaması 60 karede 5.5 sn (737 kareye ≈ 68 sn) ve 2 çekirdekte render ile aynı CPU'yu paylaşacağından üst üste bindirme toplamı kısaltmaz; sıralı kare birleştirme karmaşıklığı getirir. Seçilmedi.
- Aday 3, işçi sayısı (96 kare, 2 çekirdek): 1 işçi 95.5 sn, **2 işçi 76.2 sn**, 3 işçi 79.9 sn, 4 işçi 77.3 sn -> 2 çekirdekte 2 işçi zaten en iyisi (varsayılan `min(CPU,4)` = 2); 3 işçi daha yavaş. Değişiklik yok.
- Darboğaz çizim içeriğinin kendisinde (yazılımsal Canvas2D/SwiftShader maliyeti, `engine.html`), yani kare yakalamada değil.

> ⚠️ Kare başına süre yakalama yöntemine değil tuval çizim işine bağlı: `draw()` hızlı döner, maliyet ilk piksel okumasında ortaya çıkar. Ölçerken `draw()` süresine bakmak yanıltır.
> ⚠️ 2 vCPU'lu runner'da işçi sayısını 2'nin üstüne çıkarmak kazandırmıyor (ölçüldü); `FABRIKA_RENDER_WORKERS` varsayılanı kalmalı.

### Öneriler
- (kod, ayrı dal) `engine.html` içinde karede pahalı işleri azaltmak: bulanıklık/gölge `filter` çağrılarını önbellekle, kare arasında değişmeyen katmanları (arka plan, kartlar) önceden çizip `drawImage` ile kullan. Gerçek kazanç buradan gelir; başka dallarla çakışmamak için şimdilik yapılmadı.
- (kalite/süre dengesi) spec'teki isteğe bağlı `fps` değerini 30 -> 24 yapmak kare sayısını %20 azaltır (~6 dk); görsel akıcılık biraz düşer, karar Serhat'ın.
- **[Serhat onayı gerekir]** `generate` işinin `timeout-minutes` değerini 40 -> 60 yapmak: render 31 dk, gerçekçi/fotoğraflı sahnelerde pay çok az. (Bu gün workflow'a dokunulmadı.)
- **[Serhat onayı gerekir / ayrı küçük PR]** `actions/checkout@v4`, `setup-python@v5`, `cache@v4` -> Node 24 destekli güncel sürümler (Node 20 Actions'ta kaldırıldı, 24 Eylül duyurusu).
- **[Serhat onayı gerekir]** `ubuntu-latest` Ubuntu 26.04'e geçti (19 Kasım). Bu çalışmada Chromium/ffmpeg ile sorun görülmedi (render tamamlandı), ancak süre değişimi ölçülmedi; kararlılık için `ubuntu-24.04` sabitleme değerlendirilebilir, ayrı karşılaştırma çalışması gerekir.

### Actions notları
- Run 45457312573 fazları: idea 71 sn, fact_check 25 sn, self_review 25 sn, tts 17 sn, render 1840 sn, notify 3 sn; render toplamın ~%92'si.
- Yeni ücretli servis/anahtar/hesap, secrets, workflow değişikliği yapılmadı.
- Araştırma raporu (2026-11-25) yeni render hızlandırıcı araç bulmadı; GPU gerektiren avatar/video modelleri (LongCat, ComfyUI) GPU'suz runner'da işe yaramaz.
