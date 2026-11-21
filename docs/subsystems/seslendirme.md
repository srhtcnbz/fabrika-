---
title: Seslendirme ve ses karışımı
type: subsystem
created: 2026-11-21
updated: 2026-11-21
sources:
  - code: fabrika/tts.py
  - code: fabrika/music.py
  - code: fabrika/ideas.py
verified_at: 6d78253
---

# Seslendirme ve ses karışımı

`fabrika/tts.py` edge-tts (ücretsiz Microsoft sinir ağı sesleri, anahtar yok) kullanır. Ses `channels.yaml`
`video.voice_name`; tempo `FABRIKA_VOICE_RATE` (varsayılan `+8%`).

1. Sahnelerin `say` metinleri `clean` ile okunuşa çevrilir (km → kilometre, % → yüzde, M.Ö. → milattan önce…).
2. Tüm anlatım **tek parça** seslendirilir; edge-tts kelime zaman damgaları (`WordBoundary`) toplanır.
3. Kelimeler sahnelere metindeki kelime sayısına göre paylaştırılır; ses, iki sahnenin konuşması arasındaki
   sessizliğin ortasından kesilir. Görüntü konuşmadan uzunsa yalnız sahne sonuna sessizlik eklenir.
4. Ses zinciri: highpass, 150 Hz sıcaklık, 3,2 kHz netlik, kompresör, limiter.
5. `fabrika/music.py` `mix`: müzik konuşurken kısılır (sidechain), son karışım -14 LUFS'a normalize edilir.

`step=voice` iki sesle (Ahmet, Emel) örnek metni Telegram'a gönderir.

> ⚠️ Eskiden her sahne ayrı seslendiriliyordu: her cümlede tonlama sıfırlanıyor, araya 0,5 sn boşluk giriyordu.
> Ses robotik ve kopuk duyuluyordu. Sahne sahne seslendirmeye geri dönme.

> ⚠️ Sahne paylaştırması kelime sayısına dayanır: edge-tts sayıları ("243") tek kelime sayar, okunuşu birkaç kelimedir.
> Kayma küçük kalsın diye Claude'dan büyük rakamları okunuşuyla yazması istenir (`fabrika/ideas.py` SESLENDİRME kuralı).

> ⚠️ Seslendirme hata verirse video sessiz üretilir, iş durmaz; log'da "seslendirme başarısız" satırına bak.
