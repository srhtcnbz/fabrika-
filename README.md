# Fabrika

Tek pipeline, çok kanal, PC'siz. GitHub Actions (cron + depolama: Releases) + Telegram (onay). Ek hesap/kart yok..

## Akış
Her 30 dk → review: onayları oku → publish: onaylı + `publish_hours` saati gelmiş videoyu yükle
          → generate: kanalın `generate_hour` saati geldiyse ve kota dolmadıysa (veya `/uret`) günlük videoyu üret (fikir → video → Releases → Telegram ✅/❌) → gerekirse tekrar publish
Üretim saatini `channels.yaml` içindeki `generate_hour` ile kanal başına değiştir (cron'a dokunma).

## Kurulum (bir kez)
1. Bu klasörü GitHub'da **private** repo yap.
2. (Depolama için bir şey yapma: videolar/kuyruk repodaki Releases'te tutulur.)
3. @BotFather'dan Telegram bot aç → `TG_TOKEN`; kendi chat id'n → `TG_CHAT_ID`.
4. `CLAUDE_CODE_OAUTH_TOKEN` (abonelik; PC'de `claude setup-token` ile alınır; alternatif: `ANTHROPIC_API_KEY`). `FAL_KEY` + `FAL_VIDEO_MODEL` yalnızca `engine: ai` kanalı için gerekir.
5. YouTube (otomatik yükleme) — bir kez:
   1. console.cloud.google.com → yeni proje → **YouTube Data API v3**'ü etkinleştir.
   2. OAuth izin ekranı: External → yayın durumunu **"In production"** yap (Testing'de refresh token 7 günde ölür).
   3. Credentials → OAuth client ID → tür **"TVs and Limited Input devices"** → `YT_CLIENT_ID` ve `YT_CLIENT_SECRET` secret'ları.
   4. Actions → **youtube-auth** → Run workflow. Telegram'a bağlantı + kod gelir; onayla. Gelen refresh token'ı `YT_REFRESH_DEMIRYOLU_YT` secret'ına yapıştır, Telegram mesajını sil.
   Not: yeni Google API projelerinde doğrulama (audit) yapılana kadar YouTube yüklenen videoyu zorla **özel** yapabilir; bot bunu Telegram'a bildirir. `YT_PRIVACY` (public|unlisted|private) ile gizlilik seçilir.
6. TikTok: developer.tiktok.com'da app aç, Content Posting API → `TT_*` secret'ları.
   Denetim geçene kadar videolar özel yüklenir (TT_PRIVACY=SELF_ONLY).
7. Actions sekmesinden `fabrika` → Run workflow → `generate` ile test et.

## Telegram komutları (kontrol paneli)
/durum (eksik anahtarlar, kuyruk, son hata) · /uret (şimdi 1 video) · /anahtarlar (GitHub secret bağlantısı + liste) · /yardim
Komutlar Cloudflare Worker webhook'uyla anında Actions'a iletilir; Worker kurulu değilse bot yalnızca zamanlayıcı çalışınca bakar (aşağıda).

## Zamanlayıcı
GitHub `schedule` güvenilmez: e8b71ee'de cron değişince hiç çalışma tetiklenmedi, `/uret` saatlerce yanıtsız kaldı. Bu yüzden **Cloudflare Worker** öneriliyor
(`workers/telegram-dispatch/`, kurulum: [workers/telegram-dispatch/README.md](workers/telegram-dispatch/README.md)):
- Telegram webhook'u: `/uret` yazınca Worker hemen "🛠 Tamam…" yanıtlar ve update'i `workflow_dispatch` (`telegram_update`) ile Actions'a iletir.
- Cloudflare cron `0,30 10-17 * * *` (UTC) = TR 13:00-20:30, 30 dk'da bir `step=auto` tetikler.
- Kurulumdan sonra GitHub'da `FABRIKA_TELEGRAM_WEBHOOK=true` değişkeni şart; yoksa `poll` webhook'u siler.

`fabrika.yml` içindeki GitHub cron (`0,30 10-20 * * *`, TR 13:00-23:30) yalnızca gecikmeli yedektir. Dış servis (cron-job.org) kullanılmıyor.

Kota (özel repo ücretsiz 2.000 dk/ay). İş akışı ikiye bölündü: hafif `poll` (review + publish + preflight, ~1 dk) ve yalnızca gerektiğinde çalışan ağır `generate` (~18 dk):
- Webhook ile `/uret` = 1 poll dakikası + (kota/saat uygunsa) generate. Worker cron'u 30 dk × 13-20 ≈ 16 hafif poll/gün.
- 16 hafif poll/gün × 1 dk + 1 generate ≈ 1.030 dk/ay. Worker kurulup kararlı olunca GitHub yedeğini günde 2-3 slota indirin; aksi halde aynı dakikada çift poll olabilir.
- Günde 2 video (tek generate işinde) + 16 poll ≈ 1.660 dk/ay.
- Günde 3 video ancak daha az poll (~8, saatlik) ya da self-hosted runner ile sığar.
- Eski "~35 × 1 dk ≈ 1.100" hesabı yanlıştı: ağır kurulumlu 72 sn'lik poll 2 dk faturalanıyordu (Actions her işi yukarı yuvarlar).

## Marka ve stil
`brands/hat_atolyesi.json` (isim, renkler, font) + `fabrika/engine.html` (çizim motoru). Varsayılan motor `blueprint`: Claude sahne spec'ini (hook / diagram / compare / steps / fact / outro) yazar,
`fabrika/spec.py` doğrular, motor 1080x1920 mp4 çizer. Ücretsizdir (fal gerekmez). Telegram'da video + "kontrol et" iddia listesi gelir.
`voice: true` → ücretsiz Türkçe seslendirme (edge-tts), olmazsa sessiz devam eder. `engine: ai` → eski fal.ai yolu.

## Yeni kanal / hesap
`channels.yaml`'a blok ekle + ilgili refresh token secret'ını workflow `env`'ine ekle.

## Bilinen sınırlar
- Seslendirme edge-tts ile isteğe bağlı; Actions'ta ağ erişimi yoksa video sessiz üretilir.
- YouTube tamamen şablonlu/seri içeriği 'özgün olmayan' sayıp gelir paylaşımını kısıtlayabilir; her videoya gerçek bilgi/anlatım kat, onay kuyruğunu kullan.
- Hesaplar arası aşırı benzer içerik/spam, platform ban riski yaratır; onay kuyruğu bunun için var.


