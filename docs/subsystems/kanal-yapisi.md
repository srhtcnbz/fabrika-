---
title: Kanal yapısı: seriler ve iki kaynak (Fabrika + Grokbot)
type: subsystem
created: 2026-11-22
updated: 2026-12-19
sources:
  - code: fabrika/series.py
  - code: channels.yaml
  - code: channel_setup.json
  - code: fabrika/publish_yt.py
  - code: fabrika/analytics.py
  - code: fabrika/fragman.py
verified_at: aebb52b
---

# Kanal yapısı

PromptLab kanalına iki sistem video yükler: Fabrika (bu repo, günde 1) ve kullanıcının **Grokbot**'u (dışarıda; bu repodan erişilemez).
Kanal tek bir yapı gibi görünsün diye:

- **Seriler** (`channels.yaml` `series`): Ya Böyle Olsaydı?, Tarihin Gizemleri, Uzayın Sırları, Okyanusun Sırları, Bilim Şokları, Gökyüzü Takvimi.
  Claude her videoya bir seri seçer (`series` alanı); başlık "Seri #N: ..." olarak yüklenir (`fabrika/publish_yt.py`), video serinin
  oynatma listesine eklenir (`fabrika/series.py` `add`, liste yoksa oluşturulur; kimlikler `meta["playlists"]`).
- **Kimlik**: "şaşırtıcı ama doğru"; konu alanı serbest, seriler büyüyen bir liste (12 seri: uzay, okyanus, tarih, bilim, insan vücudu,
  hayvanlar, teknoloji, tuhaf yerler, psikoloji, gündelik bilim, varsayımlar, gök olayları).
- **Deneme / kazanan dengesi** (`fabrika/series.py` `pick`, `channels.yaml` `explore: 0.3`): videoların ~%30'u en az denenmiş seriden,
  kalanı en iyi giden 3 seriden (3:2:1 ağırlık) seçilir; günlük raporda seri tablosu var. 30-40 video sonra gerekirse daraltılır.
- **Tarama**: günlük raporda kanaldaki tüm videolar (Grokbot dahil) başlıklarındaki anahtar kelimelere göre serilere yerleştirilir (`sweep`).
- **Ortak öğrenme**: analiz kanaldaki tüm videoları kapsar (`source`: fabrika/diğer); konu tekrarını önlemek için tüm başlıklar
  `meta["channel_titles"]` ile fikir geçmişine girer.
- Kanal açıklaması ve anahtar kelimeler `channel_setup.json`, `step=channel_apply` ile uygulanır.

> ⚠️ Seri sınıflandırmasında sıra önemli: "Kleopatra ... Ay'a ..." başlığı Uzay'a düşüyordu; Tarihin Gizemleri listede Uzay'dan önce.
> Türkçe "ay" (Ay/ay) ve "ya" (Dünya) gibi kısa anahtarlar yanlış eşleşir; yalnız ekli biçimleri kullan ("ay'ın", "ay'da").

> ⚠️ `channel_apply` "update: ok" dönse de açıklama hemen değişmeyebilir; kontrol için `step=channel_show`.

> ⚠️ YouTube kısa sürede çok oynatma listesi oluşturulursa 429 verir; `sweep` ilk hatada durur, kalanlar ertesi günkü raporda eklenir.

## Fragman A/B (uzun video öncesi)

Uzun (8-12 dk) video üretmeden önce konu ve tarz, ~1 dk dikey fragmanlarla ölçülür (29 Kas). `channels.yaml` `fragman.adaylar`
listesindeki her aday (konu x tarz: `belgesel` | `merak`) bir kez üretilir; günde en fazla `per_day` tanesi, günün normal
video kotasının içinden. Fragmanda seri seçimi ve konu tekrarı kontrolü yapılmaz (konu sabit), süre tavanı `max_sec` (58).
Her aday `min_age_h` (48) saat yayında kalınca Telegram raporunda puanla (izlenme % + 0,5 x geçilmeyen % + günlük izlenme) kazanan çıkar.

> ⚠️ Süre tavanı `spec.SHORTS_MAX_SEC` modül değişkeni; `main.generate` her video için 58/40 olarak yeniden ayarlar. Başka yerden
> `validate` çağırıyorsan bu değere güvenme.
> ⚠️ 7 gün sonra 300 izlenme altındaki videolar gizlenir; gizlenen fragman raporda "henüz yayında değil" görünür. Kazananı 7. günden önce oku.

> ⚠️ Shorts'a özel kapak yükleme (`publish_yt.set_cover`, `thumbnails.set`) dağıtımı kesiyor: kapaklı 8 Ara videoları 2-5 izlenme,
> kapak kapatıldıktan sonraki 9 Ara videoları 317-929 izlenme aldı. `COVER_ENABLED` kapalı kalmalı.

## İkinci kanal: PromptLab Facts (İngilizce, 13 Ara)

`channels.yaml` → `promptlab_en`, YouTube hesabı `facts_yt`. Günde 2 video, üretim TR 16:00'dan sonra, yayın 18:00 ve 20:00,
sinematik belgesel. İlk videolar onaylıydı; 19 Ara'da Serhat otomatik yayını açtı (`auto_publish: true`): onay bekleyen videolar 3 gün sonra
bakılmadan siliniyordu (`main._expire_pending`). `main.publish` bekleyen ve `min_score`'u geçen videoları da yayına alır; günde en fazla slot sayısı kadar (2) çıkar. Yetki: `youtube-auth.yml` `account=facts_yt`; token şifreli depoda
(`meta["yt_refresh"]["facts_yt"]`), secret yok.

> ⚠️ Ana (Türkçe) kanal `channels.yaml` içinde İLK sırada kalmalı: performans verisi, budama, vitrin ve önizleme `load_channels()[0]` kullanır.

> ⚠️ Çalışma başına tek video üretilir (`busy`): iki kanal aynı işte üretirse 50 dakikalık iş sınırı aşılır.

> ⚠️ Yetki bağlantısında Google hesap/kanal seçtirir: yanlış kanal seçilirse İngilizce videolar Türkçe kanala yüklenir.
