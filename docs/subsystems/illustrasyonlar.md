---
title: Yapay zekâ illüstrasyonları ve kalite kapıları
type: subsystem
created: 2026-11-24
updated: 2026-11-24
sources:
  - code: fabrika/illus.py
  - code: fabrika/imggen.py
  - code: fabrika/video.py
  - code: fabrika/main.py
  - code: fabrika/spec.py
  - code: fabrika/engine.html
  - code: fabrika/ideas.py
  - code: channels.yaml
  - code: tests/test_illus.py
  - ext: https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/
verified_at: 76c3cdf
---

# Yapay zekâ illüstrasyonları ve kalite kapıları

Gerçek dünyadan bir şey (kitap, insan, hayvan, bina, tarihî an) anlatılırken kutu/küreyle taklit yerine `illus` sahnesi kullanılır:
senarist İngilizce, somut bir `prompt` yazar; `fabrika/illus.py` görseli **Cloudflare Workers AI FLUX.1 schnell** ile üretir
(ücretsiz günlük kota, kart yok; secrets `CF_ACCOUNT_ID`, `CF_API_TOKEN`). Görsel `fabrika/_photos/i_<md5>.jpg`'ye iner,
motor `sIllus` ile tam ekran + yavaş kamera (zoom_in/zoom_out/pan_*) + ışık tozu çizer. Fotoğraflar için [[gorseller]].

- Stil: `look: realistic` iken fotogerçekçi sinematik (`imggen.STYLE`), diğer görünümlerde temanın `img_style`'ı (`brands/*.json`). Ayrıntı: [[gorsel-temalar]].
- Görselde yazı istenmez (`NEG`); YouTube açıklamasına "İllüstrasyonlar yapay zekâ ile üretilmiştir" notu eklenir.
- Test: `inputs[step]=imgtest` Telegram'a örnek görsel atar.

## Kalite kapıları

1. **BrokenVideo** (`fabrika/video.py` `_illus_step`): 3 denemeye rağmen görseli çıkmayan `illus` sahnesi varsa video üretilmez; Telegram'a bildirim gider, sonraki çalışma yeniden dener.
2. **Kalite tabanı**: öz denetim puanı `max(son 5'in en iyisi − 1, channels.yaml min_score)` altındaysa `LowScore` → bir kez yeni fikir.
3. **min_score: 7**: yeniden denemeden sonra da altındaysa video kendiliğinden yayınlanmaz, `pending` kalır; bota iletmek yayınlar.

> ⚠️ Cloudflare FLUX isteğine `seed` alanı eklenirse HTTP 400 döner.

> ⚠️ Gemini görsel modelleri ücretsiz anahtarla hep 429 / limit 0 verdi; yedek olarak eklenmedi.

> ⚠️ Denetçi (`CRITIC`) `illus` sahnesini diyagrama çevirmemeli; çevirirse video yine "çizim"e döner (4/10 alan test videosunun nedeni buydu). Kural prompt'ta yazılı.

> ⚠️ `preview` adımı `idea["retried"]=True` ile kalite kapısını atlar; atlamazsa ilk önizleme `LowScore: 5/10 < hedef 7/10` ile hiç video üretmeden düşüyordu.

> ⚠️ Öz puanlar 5-6 bandındayken `min_score: 7` günlük yayını durdurabilir; Telegram'daki "yayınlamadım" mesajlarını izle.
