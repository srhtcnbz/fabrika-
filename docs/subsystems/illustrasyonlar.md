---
title: Yapay zekâ illüstrasyonları ve kalite kapıları
type: subsystem
created: 2026-11-24
updated: 2026-12-23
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
verified_at: 967bdf9
---

# Yapay zekâ illüstrasyonları ve kalite kapıları

Gerçek dünyadan bir şey (kitap, insan, hayvan, bina, tarihî an) anlatılırken kutu/küreyle taklit yerine `illus` sahnesi kullanılır:
senarist İngilizce, somut bir `prompt` yazar; `fabrika/illus.py` görseli **Cloudflare Workers AI FLUX.2 klein 4B** ile üretir (11 Ara'ya kadar FLUX.1 schnell)
(ücretsiz günlük kota, kart yok; secrets `CF_ACCOUNT_ID`, `CF_API_TOKEN`). Görsel `fabrika/_photos/i_<md5>.jpg`'ye iner,
motor `sIllus` ile tam ekran + yavaş kamera (zoom_in/zoom_out/pan_*) + ışık tozu çizer. Fotoğraflar için [[gorseller]].

- Stil: `look: realistic` iken fotogerçekçi sinematik (`imggen.STYLE`), diğer görünümlerde temanın `img_style`'ı (`brands/*.json`). Ayrıntı: [[gorsel-temalar]].
- Görselde yazı istenmez (`NEG`); YouTube açıklamasına "İllüstrasyonlar yapay zekâ ile üretilmiştir" notu eklenir.
- Test: `inputs[step]=imgtest` Telegram'a örnek görsel atar.

## Kalite kapıları

1. **BrokenVideo** (`fabrika/video.py` `_illus_step`): 3 denemeye rağmen görseli çıkmayan `illus` sahnesi varsa video üretilmez; Telegram'a bildirim gider, sonraki çalışma yeniden dener.
2. **Kalite tabanı**: öz denetim puanı `max(son 5'in en iyisi − 1, channels.yaml min_score)` altındaysa `LowScore` → bir kez yeni fikir.
3. **min_score: 7**: yeniden denemeden sonra da altındaysa video kendiliğinden yayınlanmaz, `pending` kalır; bota iletmek yayınlar.

> ⚠️ Cloudflare FLUX.1 isteğine `seed` alanı eklenirse HTTP 400 döner.

> ⚠️ FLUX.1 schnell en-boy almaz, hep 1024x1024 kare verir: dikey videoda ortası kırpılıp ~576x1024 büyütülüyordu (bulanık). FLUX.2 klein
> `multipart/form-data` ister (JSON değil), adım sayısı sabit (4); 864x1536 (2x3 karo, ~156 nöron/görsel, günlük 10.000 ücretsiz nöronla ~60 görsel).
> FLUX.2 kota dışı bir hata verirse aynı çağrıda FLUX.1'e döner; kota dolunca eskisi gibi Pollinations. Eski yol: `FABRIKA_CF_IMG_MODEL=@cf/black-forest-labs/flux-1-schnell`.

> ⚠️ Cloudflare'in "daily free allocation" 429'u günün kalanı için geçerli değil, geçici (23 Ara ölçümü, [[kanal-analizi]]): 22 Ara'da 33 görselden sonra geldi,
> 30 dakika sonraki çalışmadan itibaren aynı gün 42 görsel daha üretildi. `imggen.generate` bu hatadan sonra `CF_RETRY_S` (120 sn, `FABRIKA_CF_RETRY_S`; 0 = eski yol)
> boyunca Pollinations kullanır, sonra sıradaki görselde Cloudflare'i bir kez yoklar (`cf_retry_due`); çalışıyorsa `CF_DEAD` kalkar. `CF_DEAD`'i "bu çalışmada bitti" diye okuma:
> `imggen.slow()` (öz denetim ve kalite kapısı gevşetmeleri, `review_stall`) bu yüzden çalışma içinde yeniden kapanabilir. Günlükte "Cloudflare geri geldi (N sn sonra)" / "yoklandı, hâlâ yok".
> (unverified) Hatanın kaç saniyede geçtiği bilinmiyor; bu günlük satırları onu ölçer.

> ⚠️ Gemini görsel modelleri ücretsiz anahtarla hep 429 / limit 0 verdi; yedek olarak eklenmedi.

> ⚠️ Denetçi (`CRITIC`) `illus` sahnesini diyagrama çevirmemeli; çevirirse video yine "çizim"e döner (4/10 alan test videosunun nedeni buydu). Kural prompt'ta yazılı.

> ⚠️ `preview` adımı `idea["retried"]=True` ile kalite kapısını atlar; atlamazsa ilk önizleme `LowScore: 5/10 < hedef 7/10` ile hiç video üretmeden düşüyordu.

> ⚠️ Öz puanlar 5-6 bandındayken `min_score: 7` günlük yayını durdurabilir; Telegram'daki "yayınlamadım" mesajlarını izle.
