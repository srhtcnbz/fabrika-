---
title: Sinematik belgesel modu ve stok video (Pexels)
type: subsystem
created: 2026-12-09
updated: 2026-12-15
sources:
  - code: fabrika/stock.py
  - code: brands/tema_belgesel.json
  - code: fabrika/engine.html
  - code: fabrika/standartlar.py
  - code: fabrika/kalite_kontrol.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: tests/test_stock.py
  - code: tests/test_sinema.py
  - code: tests/test_en_kanal.py
verified_at: b5d969c
---

# Sinematik belgesel modu

Serhat'ın isteği (8-9 Ara): "daha sinematik, daha belgesel film gibi". Belgesel videolar yapay zekâ görseli yerine **gerçek stok çekim**
(Pexels, ücretsiz, `PEXELS_KEY` secret'ı) kullanır ve motor [[gorsel-temalar]] içindeki `tema_belgesel` markasıyla sinema diline geçer.

## Akış

1. `main.belgesel_due`: `channels.yaml` → `belgesel.slots` (0 tabanlı; şu an `[1, 3]` = günün 2. ve 4. videosu). Haber ve fragman videoları hariç.
   Belgesel videoda `FABRIKA_THEME=tema_belgesel`, `ideas.CINEMA[0]=True` (senaryoya `_cinema_note`), `spec.voice_style="belgesel"` (Charon, yavaş anlatıcı; [[seslendirme]]).
2. Senarist her hook/illus/outro sahnesine `"stock": "2-4 İngilizce kelime"` yazar; `prompt` yine verilir (yedek).
3. `stock.resolve(spec, ideas._ask)`: sahne başına Pexels'ten 4 dikey aday → numaralı ızgara (`_stok_aday.jpg`) → yapay zekâ anlatıyı gösteren adayı seçer
   (0 = hiçbiri). Hiçbiri uymazsa seçici daha genel bir arama önerir (`yeni`), bir kez daha aranır; yine uymazsa sahne görsele döner. Seçilen klipten 720x1280, 30 fps kareler çıkarılır (`_photos/v_<hash>/`), açıklamaya Pexels kaynak satırı eklenir.
4. Motor kareleri `window.prep(t)` ile çizimden hemen önce tek tek yükler (en fazla 8 bellekte).
5. Kalite kapısı sinema modunda hareket kurallarını yalnız uyarı sayar; sahne tavanı 8 sn ([[kalite-standartlari]]).

## Sinema görünümü (`theme.cinema`)

Sahneler arası 1 sn yumuşak (smoothstep) çapraz geçiş: önceki çekim kendi kamera hareketiyle akmaya devam eder (`cineShot`), üst/alt 128 px sinema şeridi, Lora serif yazı (ağırlık 500),
plakasız beyaz altyazı (söylenmemiş kelimeler soluk), kutusuz harf aralıklı bölüm başlığı. Punch-in, toz, el kamerası, darbe zoom, flaş yok;
`sinema` ritmi 64 bpm, SFX vuruşu yok. Uzun gerçek çekim ikiye bölünmez (`shots.split_long`).

> ⚠️ Yapay zekâ görselleri için yazılmış hareket kuralları (kamera_hareketi, saniye_hareket...) sakin gerçek çekimi "hareketsiz" sayıp
> 8 Ara'daki Ay belgeselini düşürdü. Bu yüzden `kalite_kontrol.olc` sinema modunda bunları uyarıya çevirir; yeni bir hareket kuralı eklerken
> `HAREKET_KURALLARI` kümesine de ekle.

> ⚠️ Pexels'in ilk sonucu çoğu zaman anlatıyı göstermez (lazer yerine teleskop, fosil yerine taze kabuk, tam yerine kısmi tutulma).
> Yapay zekâ seçimi kapatılırsa (`ask=None`) bu geri gelir.

> ⚠️ Öz denetim (`ideas.critique`) düzeltilmiş spec'i `validate` ile yeniden kurar: üst alanlar (`voice_style`) ve sahne kareleri kaybolur.
> Kod bunları geri koyar; sorgusu (`stock`) değişmeyen sahne aynı videoyu korur, değişen yeniden aranır. Kare listeleri denetçiye gönderilmez.

> ⚠️ `engine.html` içinde sinema yardımcısının adı `CINE()`: `C` adı 3D kodda yerel değişken olarak kullanılıyor (gölgelenme hatası).

> ⚠️ Geçişte önceki çekimi başka bir ölçekle çizmek ilk karede zıplama yapar (9 Ara, Serhat fark etti; kare farkı 3,6 → 11).
> Önceki çekimi `cineShot(p, p.dur + u)` ile, kendi hareketinin son konumunda çiz; kinetik katmanın sahne başı itmesi sinemada kapalı.
> Ease-out geçiş de ilk karede sıçratır: smoothstep kullan. Kare indeksinde `+1e-4` şart (3,8333×30 = 114,999 → aynı kare iki kez, takılma).

> ⚠️ Bölüm başlığı (`cineTag`) metni `UP()` ile, videonun diliyle (`S.lang`) büyütür. Türkçe kural sabitken İngilizce kanalın
> başlıkları "RİSES", "ANTARCTİCA" diye noktalı İ ile çiziliyordu (14 Ara'da üretilen İngilizce videolar böyle). Motorda yeni bir büyük harf
> dönüşümü gerekirse `toLocaleUpperCase('tr')` yazma, `UP()` kullan. Test: `tests/test_en_kanal.py` (node ile gerçek işlevi çalıştırır).

## Ölçüm

`perf_table` çıktısında belgesel videolar `seri [belgesel]` diye işaretlenir; aynı gün, aynı saatlerdeki diğer videolarla izlenme ve
izlenme oranı karşılaştırılır. Önizleme adımı (`step=preview`) belgesel modu açıksa belgesel üretir.
