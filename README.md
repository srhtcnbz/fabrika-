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
4. `CLAUDE_CODE_OAUTH_TOKEN` (abonelik; PC'de `claude setup-token` ile alınır; alternatif: `ANTHROPIC_API_KEY`), `FAL_KEY` secret; `FAL_VIDEO_MODEL` variable (kullanacağın video modeli).
5. YouTube: Google Cloud'da OAuth client → her hesap için bir kez refresh token al → `YT_REFRESH_<HESAP>`.
6. TikTok: developer.tiktok.com'da app aç, Content Posting API → `TT_*` secret'ları.
   Denetim geçene kadar videolar özel yüklenir (TT_PRIVACY=SELF_ONLY).
7. Actions sekmesinden `fabrika` → Run workflow → `generate` ile test et.

## Yeni kanal / hesap
`channels.yaml`'a blok ekle + ilgili refresh token secret'ını workflow `env`'ine ekle.

## Bilinen sınırlar
- Seslendirme (TTS) adımı video.py içinde yer tutucu; sağlayıcı seçilince eklenecek.
- Hesaplar arası aşırı benzer içerik/spam, platform ban riski yaratır; onay kuyruğu bunun için var.
