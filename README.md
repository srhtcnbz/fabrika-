# Fabrika

Tek pipeline, çok kanal, PC'siz. GitHub Actions (cron + depolama: Releases) + Telegram (onay). Ek hesap/kart yok..

## Akış
Her 15 dk → generate: kanalın `generate_hour` saati geldiyse günlük kotayı üret (fikir → AI video → Releases → Telegram ✅/❌)
          → review: onayları oku → publish: onaylı + `publish_hours` saati gelmiş videoyu yükle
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
Bot, dış zamanlayıcının tetiklediği saatlerde bakar (aşağıda).

## Zamanlayıcı (cron-job.org, ücretsiz)
GitHub'ın kendi cron'u saatlerce gecikebiliyor; asıl tetik cron-job.org:
1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate: Repository access *Only select* `fabrika-`, Permissions → **Actions: Read and write**. Başka izin verme.
2. cron-job.org → Create cronjob: URL `https://api.github.com/repos/srhtcnbz/fabrika-/actions/workflows/fabrika.yml/dispatches`,
   zaman dilimi Europe/Istanbul, her 15 dk, saat 13-20 (+ istersen 08, 10, 22).
   Advanced: method **POST**, headers `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `Content-Type: application/json`,
   body `{"ref":"main","inputs":{"step":"auto"}}`. Başarılı yanıt: **204**.
Kota: ~35 çalışma/gün × ~1 dk ≈ 1.100 dk/ay (özel repo ücretsiz kota 2.000 dk).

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
