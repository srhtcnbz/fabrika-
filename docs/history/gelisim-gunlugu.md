---
title: Günlük gelişim günlüğü
type: history
created: 2026-11-24
updated: 2026-11-24
sources:
  - code: fabrika/render_scenes.py
  - code: fabrika/frame_split.py
  - code: tests/test_frame_split.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/look.py
  - code: tests/test_look.py
verified_at: 53635f1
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
