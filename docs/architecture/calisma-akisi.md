---
title: Çalışma akışı (review → publish → generate → publish)
type: architecture
created: 2026-11-16
updated: 2026-12-25
sources:
  - code: fabrika/storage.py
  - code: requirements-poll.txt
  - code: workers/telegram-dispatch/src/index.js
  - code: fabrika/notify.py
  - code: fabrika/timing.py
  - code: .github/workflows/fabrika.yml
  - code: fabrika/main.py
  - code: channels.yaml
  - code: fabrika/ideas.py
  - code: fabrika/diag.py
  - code: fabrika/video.py
verified_at: 9ee1466
---

# Çalışma akışı

Fabrika bir sunucuda değil, GitHub Actions'ta çalışır. `fabrika` iş akışı (2026-11-22'den beri) iki işe bölünür:

- **`poll`** (hafif, ~1 dk, zaman aşımı 10 dk): `requirements-poll.txt` ile yalnızca pyyaml/requests/Google istemcileri kurulur;
  `review` → `publish` → `preflight` çalışır. `preflight` (`fabrika/main.py`), `generate()` ile aynı `_due` kararını verir
  ve `generate=true|false` çıktısı yazar; `force_generate`'i silmez.
- **`generate`** (ağır, ~18-21 dk, zaman aşımı 40 dk): yalnızca `preflight` true dediyse ya da elle ağır adım
  (`generate`, `preview`, `voice`, `report`, `asr`, `tts_compare`, `diag`, `channel_*`) seçildiyse koşar. Playwright Chromium,
  Whisper/HuggingFace modeli `actions/cache@v4` ile önbelleklenir; tek `pip install -r requirements.txt` yeter. Sırayla `generate`, `publish`.
  Aşama süreleri günlüğe `phase start/end: idea | fact_check | self_review | tts | render | notify` olarak düşer
  (`python -u` + `PYTHONUNBUFFERED`, `tee` arkasında tamponlanmasın diye).

GitHub `schedule` yedeği yalnızca TR 13:30 ve 20:30 (`30 10,17 * * *`). Asıl tetik cron-job.org'dur; saati repo'dan değil
cron-job.org panelinden Serhat değiştirir (README "Zamanlayıcı"). Dört adım:

1. **review** (`fabrika/main.py:123`): Telegram'daki onay/red butonlarını, komutları
   (`/durum`, `/uret`, `/notlar`…) ve serbest metin notlarını işler. Notlar `meta["notes"]`
   içinde son 20 tane tutulur ve sonraki videoların fikir üretimine verilir.
2. **publish** (`fabrika/main.py:198`): `approved` durumundaki videoları YouTube/TikTok'a yükler.
3. **generate** (`fabrika/main.py:28`): kanalın `generate_hour` saati geçtiyse ve bugünkü
   kota (`videos_per_day`) dolmadıysa video üretir, Releases'e koyar, Telegram'a gönderir.

> ⚠️ Kota her yerde `main.made_today` ile sayılır (`_due` dahil): öz denetimde `min_score` altında kalıp yayınlanmayan video kotadan düşülür
> (günde en fazla `LOW_EXTRA` = 2), yerine sonraki çalışmada yenisi üretilir. `_due` 18 Ara'ya kadar ham sayıya bakıyordu: `preflight`
> "kota doldu" deyip `generate` işini hiç başlatmadı, 14 ve 17 Ara'da gün 5 yerine 4 yayınlanabilir videoyla kapandı. Yeni bir kota
> denetimi yazarken kuyruğu elle sayma. Test: `tests/test_slots.py` `test_low_video_keeps_channel_due`.
4. **publish** tekrar: `auto_publish` kanallarında yeni videoyu aynı çalışmada yükler.

Kanal ayarları `channels.yaml` içindedir. Şu anki tek kanal: günde 1 video, 13:00'ten
sonra üretim, `auto_publish: true` (`channels.yaml:11-14`).

## Onaylı ve otomatik yayın

- `auto_publish: false`: video `pending` olarak kuyruğa girer, Telegram'a ✅/❌ butonlarıyla
  gelir; onaylanınca `approved` olur.
- `auto_publish: true`: video doğrudan `approved` girer (`fabrika/main.py:79`), Telegram'a
  butonsuz, "🤖 Otomatik yayına gidiyor" başlığıyla bilgi olarak gelir
  (`fabrika/notify.py:45`).
- **Yayın saatleri** (`publish_slots`, `slot_open` in `fabrika/main.py`): tanımlıysa onaylı video, o gün yayınlanan
  video sayısı saati gelmiş slot sayısından azsa yüklenir. Kanal ayarı 12:30/15:00/18:00/20:00/22:00 (TR),
  `slots_from: 2026-12-01`. Üretim sabah biter, videolar onaylı kuyrukta bekler. Vitrin videosu slot beklemez.

> ⚠️ Slotlar 30 dakikalık tetikleme aralığıyla işler: video slot saatinden en fazla ~30 dk sonra çıkar.
> Sayım `published_at` tarihine (TR) göredir; gün içinde slot kaçarsa sonraki tetiklemede telafi edilir, ama günde slot sayısından fazla video çıkmaz.

> ⚠️ `meta["best"]` (Claude'a "iyi örnek" olarak verilen son sahne) yalnızca elle onaylanan
> videoda güncellenir (`fabrika/main.py:146`). `auto_publish` açıkken bu değer donar; kalite
> geri bildirimi artık yalnızca Telegram notlarından gelir.

> ⚠️ Video en az bir platformda yayınlandıysa ve kalan platformların kimlik bilgisi hiç yoksa `published` olur ve depodan silinir
> (`fabrika/main.py` `publish`). Eskiden TikTok anahtarı olmadığı için YouTube'daki 14 video `approved` kalıp depoda birikmişti.

> ⚠️ İş akışındaki GitHub `schedule` tetiği yalnızca yedek (`0,30 10-20 * * *`): saatlerce gecikir, e8b71ee'den sonra hiç tetiklenmedi.
> Asıl tetik `workers/telegram-dispatch/` Cloudflare Worker'ı (cron + Telegram webhook → `workflow_dispatch`). O kurulmadan
> "üretildiği gibi yükle" pratikte günde 1-2 çalışmaya bağlı kalır.

> ⚠️ Worker canlıyken `deleteWebhook` ÇAĞIRMA ve GitHub değişkeni `FABRIKA_TELEGRAM_WEBHOOK=true` ayarla: `notify.poll()` o zaman
> getUpdates'e girmez (409'da webhook'u silerdi). `/uret` onayını Worker anında yollar; yine de Actions `telegram_update`'i işleyip
> `meta["force_generate"]`'ı yazmalı. Webhook modunda `schedule`/cron çalışması yeni sohbet görmez, yalnızca kuyruk+yayın+preflight yapar.

> ⚠️ `/uret` `review()` içinde `meta["force_generate"]`'ı yazar; `preflight` yalnızca review'dan SONRA, aynı `poll` işinde
> koşarsa görülür. Sırayı değiştirirsen komut bir sonraki tetiklemeye kalır.

> ⚠️ Her Actions işi en az 1 dk faturalanır ve yukarı yuvarlanır: 72 sn'lik bir poll 2 dk tutar. Bu yüzden poll hafif tutulur;
> ayrı bir "preflight" işi eklemek her poll'a +1 dk daha bindirir (preflight poll'un son adımıdır).

> ⚠️ Poll işine Playwright, Chromium, faster-whisper, edge-tts ya da Claude CLI geri koyma: kurulum ~45 sn ekler ve her poll
> yeniden 2 dk'ya çıkar. `main.py` içindeki `ideas/video/analytics` içe aktarımları bu yüzden fonksiyon içindedir.

> ⚠️ `concurrency: fabrika` için `cancel-in-progress: true` ASLA kullanma: yeni bir poll çalışan generate'i (20 dk, ödenmiş
> API çağrıları) iptal ederdi. Sıradaki çalışma bekler.

> ⚠️ `generate` işinin `if` koşulu `always()` içerir: elle ağır adımda `poll` atlanır ama generate yine koşmalı. Poll başarısızsa generate koşmaz.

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

> ⚠️ Telegram komutları (`/youtube`, `/uret`) Worker yokken yalnızca bir çalışma sırasında `getUpdates` ile okunur ve
> saatlerce bekleyebilir; `step=review` ile elle tetiklemek gerekir. Worker varsa update `telegram_update` girdisiyle gelir.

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
(mit/gerçek, boyut karşılaştırma, zaman çizelgesi…) zorunlu tutulur. `step=preview` bir test videosunu yayınlamadan sadece Telegram'a gönderir (`inputs.arg` ile kanal seçilir, ör. `promptlab_en`; kare kartı `logs` release'ine `ozet.jpg` diye çıkar).
Yayında sıra: önce güncel yöntemin (`analytics.NESIL`) videoları, eskiler yedek (`main.yayin_sirasi`).

> ⚠️ Tam deneme üretimle aynı günlük kotayı yer (Cloudflare görsel, Gemini ses). 24 Ara gecesi 4 denemeden sonra görsel kotası bitti (03:00'te yenilenir).

> ⚠️ Telegram'a yazılan her komut olmayan mesaj kalıcı not olur ve fikir istemine "hepsine MUTLAKA uy" diye girer.
> 20 Kasım'da tek not "Durdur" idi; Claude bu yüzden senaryo yazmayı reddetti ve her gün yedek şablon üretildi.
> Notları `/notlar` ile gör, `/notsil` ile temizle.

İlgili: depolama GitHub Releases'te (`fabrika/storage.py`), çizim motoru
`fabrika/engine.html`; bunların sayfaları henüz yok.

## Depolama ve gizlilik

- `fabrika/storage.py`: kuyruk, meta ve videolar GitHub Releases'ta **şifreli** (AES-256, `openssl enc -pbkdf2`) durur; anahtar `STATE_KEY`
  (iş akışlarında `secrets.STATE_KEY || secrets.YT_CLIENT_SECRET`). Şifresiz eski dosyalar okunur, ilk kayıtta şifrelenir.
- Telegram güncellemesi iş akışına `inputs.telegram_update` ile gelir ama env'e konmaz; `notify._event_update` `GITHUB_EVENT_PATH`'ten okur.
- `pending` video 3 günden eskiyse `publish` başında reddedilir ve depodan silinir (`_expire_pending`).
- Sessiz mod (`FABRIKA_TG_QUIET`, varsayılan açık): otomatik yayına giden video ve "Yayınlandı" mesajları anında gönderilmez, `meta["digest"]`'e yazılır ve günlük kanal raporunun başında "Son 24 saat" olarak gelir. Hatalar, uyarılar, komut yanıtları ve test videoları anında gelir.
- Tetikleme: asıl tetik Cloudflare Worker (her 30 dk + Telegram mesajında anında); GitHub cron yalnızca 2 saatte bir yedek.

> ⚠️ Actions günlüğü job/step env değerlerini açık yazar (secret'lar hariç). Repo public iken kişisel veri (Telegram mesajı, not) env'e konmamalı.

> ⚠️ Şifreli bir depolama dosyası anahtarsız okunursa `storage.NoKey` fırlar; boş kuyruk/meta gibi davranılsa ilk kayıtta tüm durum silinirdi. STATE_KEY'i değiştirmek eski dosyaları okunmaz yapar: önce eski anahtarla indirip yenisiyle yükle.

> ⚠️ Private repoda ücretsiz Actions dakikası (2000/ay) Worker + GitHub cron'un ikisi birden 30 dk'da bir çalışmasıyla 27 Kasım'da bitti; tüm işler "spending limit" ile başlamadan düştü.
