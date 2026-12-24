---
title: Seslendirme ve ses karışımı
type: subsystem
created: 2026-11-21
updated: 2026-12-25
sources:
  - code: fabrika/tts.py
  - code: fabrika/music.py
  - code: fabrika/ideas.py
verified_at: 8fe7026
---

# Seslendirme ve ses karışımı

`fabrika/tts.py` önce **Gemini TTS** dener (`GEMINI_API_KEY` secret'ı varsa; ücretsiz katmanı olan
`gemini-3.8-flash-tts` (ana), olmazsa `gemini-3.1-flash-tts-preview`, sonra `gemini-2.5-flash-preview-tts`; ses her gün sırayla Charon, Puck, Fenrir, Orus, Kore; `FABRIKA_GEMINI_VOICE` değişkeni verilirse hep o ses).
Gemini olmazsa edge-tts (ücretsiz Microsoft sesleri, anahtar yok) kullanılır. Ses `channels.yaml`
`video.voice_name`; tempo `FABRIKA_VOICE_RATE` (varsayılan `+8%`).

1. Sahnelerin `say` metinleri `clean` ile okunuşa çevrilir (km → kilometre, % → yüzde, M.Ö. → milattan önce…).
2. Tüm anlatım **tek parça** seslendirilir; edge-tts kelime zaman damgaları (`WordBoundary`) toplanır.
3. Kelimeler sahnelere metindeki kelime sayısına göre paylaştırılır; ses, iki sahnenin konuşması arasındaki
   sessizliğin ortasından kesilir. Görüntü konuşmadan uzunsa yalnız sahne sonuna sessizlik eklenir;
   sinema markasında bu sessizlik sınırlıdır (`NEFES`: açılışta 0,6 sn, orta sahnelerde 1 sn; [[sinema-belgesel]]).
4. Ses zinciri: highpass, 150 Hz sıcaklık, 3,2 kHz netlik, kompresör, limiter.
5. `fabrika/music.py` `mix`: her iz ölçülüp hedefe çekilir — ses -16 LUFS (HPF 80 Hz, kompresör 4:1, 3,2 kHz netlik), müzik 18 dB, efekt 15 dB altında; müzik konuşurken ayrıca kısılır. Konuşma/arka plan farkı `ses_farki_db` olarak kuyruğa yazılır (hedef ≥ 12 dB). Son karışım iki geçişli loudnorm ile standarda çekilir.

`step=voice` birkaç Gemini sesiyle ve Ahmet ile örnek metni Telegram'a gönderir.

> ⚠️ Eskiden her sahne ayrı seslendiriliyordu: her cümlede tonlama sıfırlanıyor, araya 0,5 sn boşluk giriyordu.
> Ses robotik ve kopuk duyuluyordu. Sahne sahne seslendirmeye geri dönme.

> ⚠️ Sahne paylaştırması kelime sayısına dayanır: edge-tts sayıları ("243") tek kelime sayar, okunuşu birkaç kelimedir.
> Kayma küçük kalsın diye Claude'dan büyük rakamları okunuşuyla yazması istenir (`fabrika/ideas.py` SESLENDİRME kuralı).

> ⚠️ Seslendirme hata verirse video sessiz üretilir, iş durmaz; log'da "seslendirme başarısız" satırına bak.

> ⚠️ Gemini TTS kelime zaman damgası vermez. Sahne sınırları, metin uzunluğuna göre beklenen zamana en yakın
> cümle arası sessizlikten (`silencedetect`, ≥0,16 sn) seçilir (`_cuts_from_silence`). 0,15 sn'lik kelime araları sınır sayılmaz.
> 25 Ara'dan beri bu yalnız yedek: konuşma tanıma çalıştıysa sınır `_cuts_from_words` ile bulunur (iki sahnenin komşu kelimeleri arasındaki en uzun sessizlik).

> ⚠️ Gemini TTS modelleri sık isim değiştiriyor (2.5 → 3.1 → 3.8). `FABRIKA_TTS_MODEL` değişkeniyle yeni model öne eklenebilir;
> 3.8 modellerinin istek biçimi (`voiceConfig.voice`, `speech_metadata`) farklı ve ücretsiz katmanı belirsiz.

## Kelime zamanları (altyazı için)

Gemini yolunda seslendirme ücretsiz `faster-whisper` (model `FABRIKA_ASR_MODEL`, varsayılan `base`) ile dinlenir; duyulan kelimelerin
zamanları metindeki kelimelere `difflib` ile eşlenir (`_align`), eşleşmeyenler komşulardan aradeğerlenir. Whisper yoksa kelimeler
harf sayısına göre konuşma süresine yayılır (`_proportional`). edge-tts yolunda zamanlar doğrudan `WordBoundary`'den gelir.
Sonuç her sahnede `words` alanına yazılır (`_assemble`). Kelime, metindeki sırasıyla kendi sahnesine gider; aradeğerle bulunan zamanı
sahnenin dışına taşarsa içeri çekilir (25 Ara: "bağı | zayıfladı" diye son kelime sonraki sahnede çıkıyordu).

> ⚠️ Ekranda Whisper'ın duyduğu değil, senaryodaki yazım gösterilir; Whisper yalnızca zamanlama içindir (Türkçe tanıma hataları altyazıya sızmaz).

> ⚠️ faster-whisper dosyayı PyAV ile açar; yeni PyAV sürümünde `open()` artık `metadata_errors` almıyor ve tanıma TypeError ile düşüyordu.
> `_whisper_words` sesi ffmpeg ile 16 kHz float diziye çevirip modele dizi olarak verir. `step=asr` yalnızca tanımayı test eder.

> ⚠️ Ücretsiz katmanda dakika başına istek sınırı düşük: art arda 3 istekte `gemini-3.1-flash-tts-preview` HTTP 429 verdi.
> Model listesinde sıradakine (`gemini-3.8-flash-tts`, ücretsiz anahtarla çalışıyor) geçilir. 3.8'in istek biçimi farklı (`_body`).
> `step=tts_compare` 3.1 ve 3.8'i aynı seslerle karşılaştırır.
