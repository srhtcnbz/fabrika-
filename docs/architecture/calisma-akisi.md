---
title: Çalışma akışı (review → publish → generate → publish)
type: architecture
created: 2026-11-16
updated: 2026-11-20
sources:
  - code: .github/workflows/fabrika.yml
  - code: fabrika/main.py
  - code: fabrika/notify.py
  - code: channels.yaml
  - code: fabrika/ideas.py
  - code: fabrika/diag.py
  - code: fabrika/video.py
verified_at: a631356
---

# Çalışma akışı

Fabrika bir sunucuda değil, GitHub Actions'ta çalışır. Her tetiklemede `fabrika`
iş akışı sırayla dört adımı koşturur (`.github/workflows/fabrika.yml:62`):

1. **review** (`fabrika/main.py:123`): Telegram'daki onay/red butonlarını, komutları
   (`/durum`, `/uret`, `/notlar`…) ve serbest metin notlarını işler. Notlar `meta["notes"]`
   içinde son 20 tane tutulur ve sonraki videoların fikir üretimine verilir.
2. **publish** (`fabrika/main.py:198`): `approved` durumundaki videoları YouTube/TikTok'a yükler.
3. **generate** (`fabrika/main.py:28`): kanalın `generate_hour` saati geçtiyse ve bugünkü
   kota (`videos_per_day`) dolmadıysa video üretir, Releases'e koyar, Telegram'a gönderir.
4. **publish** tekrar: `auto_publish` kanallarında yeni videoyu aynı çalışmada yükler.

Kanal ayarları `channels.yaml` içindedir. Şu anki tek kanal: günde 1 video, 13:00'ten
sonra üretim, `auto_publish: true` (`channels.yaml:11-14`).

## Onaylı ve otomatik yayın

- `auto_publish: false`: video `pending` olarak kuyruğa girer, Telegram'a ✅/❌ butonlarıyla
  gelir; onaylanınca `approved` olur.
- `auto_publish: true`: video doğrudan `approved` girer (`fabrika/main.py:79`), Telegram'a
  butonsuz, "🤖 Otomatik yayına gidiyor" başlığıyla bilgi olarak gelir
  (`fabrika/notify.py:45`).

> ⚠️ `meta["best"]` (Claude'a "iyi örnek" olarak verilen son sahne) yalnızca elle onaylanan
> videoda güncellenir (`fabrika/main.py:146`). `auto_publish` açıkken bu değer donar; kalite
> geri bildirimi artık yalnızca Telegram notlarından gelir.

> ⚠️ Bir video, kanalın **tüm** platformlarına yüklenmeden `published` olmaz
> (`fabrika/main.py:198`). TikTok anahtarları eksikse video `approved` kalır, her çalışmada
> yeniden denenir; YouTube sonucu `results` içinde tutulduğu için iki kez yüklenmez.

> ⚠️ İş akışındaki GitHub `schedule` tetiği yalnızca yedek: saatlerce gecikir ve çalışma
> atlar. Asıl tetik README'deki cron-job.org → `workflow_dispatch` (her 15 dk). O kurulmadan
> "üretildiği gibi yükle" pratikte günde 1-2 çalışmaya bağlı kalır.

> ⚠️ `generate` adımı Telegram gönderiminde hata alırsa iş akışı orada durur ve son
> `publish` koşmaz. Video yine `approved` kaydedildiği için bir sonraki çalışmada yüklenir.

> ⚠️ Claude çağrısı iki kez başarısız olursa `fabrika/ideas.py` sabit bir yedek şablonla
> ("Rayların altındaki mühendislik") video çizer. 17-20 Kasım'da bu yedek video her gün üretildi ve
> otomatik yüklendi. Artık yedek şablon `auto_publish` açık olsa da `pending` kalır, onay ister
> (`fabrika/main.py:79`).

> ⚠️ npm, kurulum betiklerini izin verilmeden çalıştırmıyor. `@anthropic-ai/claude-code` paketi
> `--allow-scripts` olmadan kurulursa `claude` komutu bozuk kalabilir. Workflow artık izinle
> kurup `claude --version` ile doğruluyor. `step=diag` ile çalıştırınca Claude'un gerçekten
> cevap verip vermediği de test ediliyor (`fabrika/diag.py`).

> ⚠️ Google OAuth izin ekranı "Testing" modundaysa YouTube anahtarı 7 günde ölür
> (`invalid_grant`). Yükleme hatası çalışmayı kırmızı yapmaz, sadece Telegram'a uyarı düşer.

> ⚠️ Telegram komutları (`/youtube`, `/uret`) yalnızca bir çalışma sırasında okunur. Harici
> zamanlayıcı yokken komut saatlerce bekleyebilir; `step=review` ile elle tetiklemek gerekir.

Bota iletilen (forward) bir video, sonraki `review` adımında indirilir ve başlığı/açıklamasıyla onaylı olarak kuyruğa girer;
`publish` kanala yükler (`fabrika/main.py` `_queue_forwarded`). Beğenilen test videosunu yayınlamanın yolu budur.

> ⚠️ Telegram botları en fazla 20 MB indirebilir; daha büyük video elle yüklenmeli. Elle yüklenen videonun `day` alanı
> `-elle` ile biter ki günlük kotaya sayılmasın.

## Gündem ve bilgi doğrulama

`meta["gundem"]` (radarın bulduğu tarihli konular) fikir istemine girer; tarihi 0-3 gün içindeki konu varsa video ona ayrılır
(`fabrika/ideas.py` `_gundem_note`). Her senaryo üretimden önce Claude'a web araçlarıyla doğrulatılır (`fact_check`); düzeltmeler
Telegram'a "📚 Bilgi doğrulaması düzeltti" olarak gelir. Doğrulama ~3-5 dk ekler; çalışma ~21 dk.

## Kalite döngüsü

Öz denetim (`fabrika/ideas.py` critique) her videoya 1-10 puan ve en zayıf 1-3 yön verir. `fabrika/main.py`
`_record_score` bunu `meta["scores"]` içinde son 30 video olarak saklar. Sonraki fikir isteminde önceki puan ve
zayıf yönler "bu video önceki videodan daha iyi olmalı" hedefiyle verilir. Otomatik yayında `meta["best"]`, son 10
videonun en yüksek puanlısından seçilir. Videolar birbirine benzemesin diye `fabrika/ideas.py` `FORMATS` listesinden her gün sırayla farklı bir anlatım kalıbı
(mit/gerçek, boyut karşılaştırma, zaman çizelgesi…) zorunlu tutulur. `step=preview` bir test videosunu yayınlamadan sadece Telegram'a gönderir.

> ⚠️ Telegram'a yazılan her komut olmayan mesaj kalıcı not olur ve fikir istemine "hepsine MUTLAKA uy" diye girer.
> 20 Kasım'da tek not "Durdur" idi; Claude bu yüzden senaryo yazmayı reddetti ve her gün yedek şablon üretildi.
> Notları `/notlar` ile gör, `/notsil` ile temizle.

İlgili: depolama GitHub Releases'te (`fabrika/storage.py`), çizim motoru
`fabrika/engine.html`; bunların sayfaları henüz yok.
