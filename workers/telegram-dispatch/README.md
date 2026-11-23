# Telegram → GitHub Actions köprüsü (Cloudflare Worker)

Neden: GitHub `schedule` güvenilmez (e8b71ee'den sonra hiç çalışma tetiklenmedi) ve Telegram yalnızca Actions içinde `getUpdates` ile okunuyordu; `/uret` saatlerce bekledi.
Worker iki iş yapar:
- **Webhook** (`POST /telegram`): Telegram mesajı gelince `/uret` için hemen "🛠 Tamam…" yanıtı yollar, update'i `workflow_dispatch` (`step=auto`, `telegram_update=<json>`) ile Actions'a iletir.
- **Cron** (`0,30 10-17 * * *` UTC = TR 13:00-20:30): `step=auto` tetikler (kuyruk + yayın + zamanı gelmişse üretim).
- `GET /health` → `ok`.

Dakika: webhook ile komut = 1 hafif poll dakikası (+ gerekirse generate). Cron ≈ 16 hafif poll/gün.

## Kurulum (sırayla)

Ön koşul: Cloudflare hesabı (ücretsiz plan yeter), Node.js, bu repo.

1. GitHub'da **fine-grained PAT** oluştur (Settings → Developer settings → Personal access tokens → Fine-grained):
   - Repository access: **Only select repositories → `fabrika-`** (başka repo yok)
   - Repository permissions: **Actions: Read and write** (Metadata: Read-only otomatik gelir)
   - Süre: istediğin kadar; bitince yenile.
2. Worker'ı dağıt:
   ```bash
   cd workers/telegram-dispatch
   npx wrangler login
   npx wrangler deploy
   ```
   Çıktıdaki adresi not al: `https://fabrika-telegram-dispatch.<hesap>.workers.dev`
3. Sırları gir (her komut değeri sorar; dosyaya/komut satırına yazma):
   ```bash
   npx wrangler secret put TG_TOKEN        # BotFather token'ı
   npx wrangler secret put TG_CHAT_ID      # senin sohbet numaran (GitHub'daki TG_CHAT_ID ile aynı)
   npx wrangler secret put GH_TOKEN        # 1. adımdaki PAT
   npx wrangler secret put WEBHOOK_SECRET  # kendi uydurduğun uzun rastgele metin (A-Z a-z 0-9 _ -)
   ```
   `TG_CHAT_ID` boşsa Worker yalnızca özel sohbetleri kabul eder; yine de ayarla.
4. Sağlık kontrolü: `curl https://fabrika-telegram-dispatch.<hesap>.workers.dev/health` → `ok`
5. Webhook'u bağla (değerleri kendi ortamında ver, geçmişe yazılmasın diye önce `read -s`):
   ```bash
   read -rs TG_TOKEN; read -rs WEBHOOK_SECRET
   curl -sS "https://api.telegram.org/bot${TG_TOKEN}/setWebhook" \
     --data-urlencode "url=https://fabrika-telegram-dispatch.<hesap>.workers.dev/telegram" \
     --data-urlencode "secret_token=${WEBHOOK_SECRET}" \
     --data-urlencode 'allowed_updates=["message","callback_query"]'
   ```
   `{"ok":true,...}` görmelisin. Kontrol: `curl -sS "https://api.telegram.org/bot${TG_TOKEN}/getWebhookInfo"`
6. **Merge sonrası** GitHub'da Settings → Secrets and variables → Actions → **Variables** → `FABRIKA_TELEGRAM_WEBHOOK` = `true`.
   Bu değişken olmadan `poll` getUpdates'e girer, 409 alır ve webhook'u siler. Sıra: önce bu değişkeni ayarla, sonra 5. adımı yap (ya da ikisini art arda).
7. Dene: Telegram'dan `/uret` yaz → saniyeler içinde "🛠 Tamam…" gelir, Actions'ta `fabrika` çalışması başlar. Günlükte `telegram komut: uret` satırı olmalı.

Worker günlüğü: `npx wrangler tail`.

## Geri alma
```bash
curl -sS "https://api.telegram.org/bot${TG_TOKEN}/deleteWebhook"
```
Sonra GitHub'da `FABRIKA_TELEGRAM_WEBHOOK` değişkenini sil (ya da `false` yap): poll yine `getUpdates` okur. İstersen `npx wrangler delete` ile Worker'ı da kaldır.

## Notlar
- Telegram yalnızca `X-Telegram-Bot-Api-Secret-Token` doğruysa kabul edilir; yanlışsa 403.
- Yalnızca `TG_CHAT_ID` sohbetinden gelen mesaj/butonlar iletilir.
- GitHub hatasında Telegram'a yine 200 döner (tekrar fırtınası olmasın); `/uret` ise "⚠️ GitHub tetiklenemedi…" yazar.
- `concurrency: fabrika` iş akışında sıraya koyar; bir çalışma sürerken gelen komutlar bekler (`cancel-in-progress` yok). GitHub aynı grupta yalnızca **bir** bekleyen iş tutar: yeni bir tetik bekleyeni düşürür. Bu yüzden Worker **cron**u, zaten `in_progress` veya `queued` bir `fabrika` çalışması varken atlar (bekleyen `/uret` iptal olmasın). İki Telegram mesajı saniyeler içinde gelirse ikincisi birincinin kuyruktaki tetiklemesini değiştirebilir.
