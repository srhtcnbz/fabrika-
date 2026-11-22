---
title: Görseller: yapay zekâ illüstrasyonu ve gerçek fotoğraf
type: subsystem
created: 2026-11-22
updated: 2026-11-22
sources:
  - code: fabrika/illus.py
  - code: fabrika/imggen.py
  - code: fabrika/photos.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
verified_at: 66427d6
---

# Görseller

3D motor gezegen ve ölçekte iyi, gerçek dünya nesnelerinde kötüydü (kitap kutuya benziyordu). Bu yüzden iki görsel kaynağı var:

- **İllüstrasyon sahnesi** (`illus`): Claude İngilizce bir sahne tarifi yazar; `fabrika/illus.py` temanın `img_style`'ıyla
  (`brands/*.json`) görsel üretir (`fabrika/imggen.py`: önce Cloudflare Workers AI FLUX.1 schnell, sonra Gemini). Motor görseli
  Ken Burns hareketiyle, bulanık arka plan ve ışık tozuyla çizer (`engine.html` `sIllus`). Açıklamaya yapay zekâ notu eklenir.
- **Gerçek fotoğraf** (`photo` nesnesi, 3D sahnede çerçeveli kart): `fabrika/photos.py` Wikimedia Commons'ta arar; yalnızca
  kamu malı/CC0/CC BY alınır, kaynak açıklamaya yazılır.

> ⚠️ Gemini görsel modelleri ücretsiz katmanda HTTP 429 verir (kota yok); kartsız yol Cloudflare. Gizli anahtarlar: `CF_ACCOUNT_ID`, `CF_API_TOKEN`.

> ⚠️ Cloudflare FLUX isteğinde `seed` alanı reddedilir (HTTP 400 "unevaluated properties '/seed'"); yalnız `prompt` ve `steps` gönder.
> Çıktı kare (1024x1024); dikey ekrana kırpılarak yerleşir, bu yüzden tarifte ana konu ortada olmalı.

> ⚠️ Commons'ta pek çok iyi fotoğraf CC BY-SA; bunlar alınmadığı için arama boş dönebilir. Nesne o zaman sahneden çıkarılır.
