# Work log

Append-only. Newest entries at the bottom.

---

## [2026-11-16] setup | docs/ wiki scaffolded

- Categories: concepts - architecture - subsystems - decisions - reference - operations - history
- Baseline commit: `0acfe06`
- Created: `docs/{CLAUDE,index,log}.md`, `raw/`, 4 `.claude/commands/docs-*`,
  and `.claude/scripts/docs-lint.py`

- Grow modunda başlatıldı. İlk sayfa: `architecture/calisma-akisi` (koddan yazıldı:
  iş akışı, `fabrika/main.py`, `fabrika/notify.py`, `channels.yaml`).

## [2026-11-20] fix | YouTube token, Claude CLI kurulumu, yedek şablon

- `calisma-akisi` sayfasına 4 tuzak eklendi (yedek şablon, npm allow-scripts, OAuth Testing modu, Telegram komut gecikmesi).
- [2026-11-20] Kalite puanı döngüsü ve preview adımı eklendi; yedek şablonun asıl nedeni: 'Durdur' notu.
- [2026-11-20] Gerçek 3D motor (three.js) eklendi; sayfa: `subsystems/3d-motor`.
- [2026-11-21] Seslendirme tek parça + kelime zamanlı kesime geçti; sayfa: `subsystems/seslendirme`.
- [2026-11-21] Gerçek dokular, HDRI, kelime altyazısı, 3D kanca (dal: gercekcilik).
- [2026-11-21] Görsel temalar eklendi; sayfa: `subsystems/gorsel-temalar`.
- [2026-11-21] Kanal analizi ve günlük rapor eklendi; sayfa: `subsystems/kanal-analizi`.
- [2026-11-21] Haftalık teknoloji radarı eklendi; sayfa: `operations/teknoloji-radari`.
- [2026-11-22] Kanal serileri ve Grokbot uyumu; sayfa: `subsystems/kanal-yapisi`.
- [2026-11-22] Actions dakikası: `fabrika.yml` hafif `poll` (review+publish+preflight) ve ağır `generate` olarak bölündü; yedek cron TR 13:30/20:30; `preflight` komutu, Playwright/whisper önbelleği, `phase` süre günlükleri, isteğe bağlı `video.fps` (varsayılan 30), `tests/test_preflight.py`. README zamanlayıcı: 30 dk, 13-20; cron-job.org'u Serhat panelden değiştirmeli. Sayfa: `architecture/calisma-akisi`.
- [2026-11-22] Telegram gecikmesi: e8b71ee sonrası GitHub cron hiç tetiklenmedi, 19:08 `/uret` saatlerce yanıtsız kaldı. `workers/telegram-dispatch/` Cloudflare Worker'ı (webhook + cron → `workflow_dispatch`) hazırlandı, deploy edilmedi; `fabrika.yml` `telegram_update` girdisi + `FABRIKA_TELEGRAM_WEBHOOK`; `notify.poll()` env-update/webhook modu, `notify.info` hata günlüğü, `review()` komut günlüğü; yedek cron `0,30 10-20`; `tests/test_notify.py`. Sayfa: `architecture/calisma-akisi`.


- [2026-11-24] Render kareleri paralel işçilere bölündü (`FABRIKA_RENDER_WORKERS`, varsayılan min(CPU,4), hata olursa tek işçi); `tests/test_frame_split.py`. Sayfa: `history/gelisim-gunlugu`.
- [2026-11-24] Görünüm anahtarı `look` (realistic varsayılan / classic): kodla gerçekçi ışık, doku, kamera, ton ayarı; ücretli API yok; `FABRIKA_LOOK`, `tests/test_look.py`. Sayfa: `subsystems/gorsel-temalar`.
- [2026-11-24] Wikimedia Commons fotoğrafları (`fabrika/photos.py`: PD/CC0/CC BY, `fabrika/_photos/` önbellek, fail-open, kaynaklar YouTube açıklamasında) ve altyazı/etiket çakışması düzeltmesi (altyazı bandı + plakalar). Ücretli API yok. Sayfa: `subsystems/gorseller`.
- [2026-11-27] engine3d çökme düzeltmesi (setup tamamlanmadan render; `isReady`, `needs3d`) ve viral kalite standartları: `fabrika/standartlar.py`, `fabrika/kalite_kontrol.py`, SFX/LUFS (`music.py`), altyazı 2-4 kelime, kamera/renk geçişi. Sayfa: `subsystems/kalite-standartlari`.

- 2026-11-27 — Kinetik katman (engine.html), SFX darbe ızgarası + sidechain pompa, iki geçişli loudnorm, örnek spec 10 sahneye bölündü; örnek render kalite kontrolden GEÇTİ (0 zorunlu ihlal, 0 uyarı).
- [2026-11-27] Gemini TTS: geçici hatada (429/5xx) zincir bir tur yeniden denenir (`FABRIKA_TTS_RETRY`, 0 = eski), `fabrika/tts_models.py`. Sayfa: `history/gelisim-gunlugu`.
- [2026-11-28] Seslendirme metin normalleştirme (`fabrika/tts_clean.py`, `FABRIKA_TTS_CLEAN=0` eski yol): km/h, °F, 1.000.000, $/€, bilimsel gösterim. Sayfa: `history/gelisim-gunlugu`.
- [2026-11-29] Seslendirme normalleştirme 2. tur: eksi sayı, CO₂/H₂O, 10x/5×, ~, &, W/Hz/µm/kg/m³ (`fabrika/tts_clean.py`, `FABRIKA_TTS_CLEAN=0` eski yol). Sayfa: `history/gelisim-gunlugu`.
- [2026-11-30] Kare yakalama CDP'ye geçti (`FABRIKA_SHOT=pw` eski yol), kare başı ~%14-23 hızlı, çıktı piksel eşit; `fabrika/shot_mode.py`, `tests/test_shot_mode.py`. Sayfa: `history/gelisim-gunlugu`.
- [2026-11-29] Fragman A/B (`fabrika/fragman.py`, `channels.yaml` `fragman`): uzun videodan önce ~1 dk dikey fragman, 2 konu x 2 tarz (belgesel/merak), günde en fazla 2; 48 saat sonra izlenme yüzdesi + geçilmeyen oranıyla kazanan Telegram raporunda. Kapatmak: `fragman.enabled: false`. Sayfa: `subsystems/kanal-yapisi`.
- [2026-12-01] Öz denetim durağanlık durdurması: puan yükselmezse kalan turlar atlanır (`fabrika/review_stall.py`, `FABRIKA_REVIEW_STALL=0` eski yol). Sayfa: `history/gelisim-gunlugu`.
- [2026-12-01] Uzun video motoru v1 (`fabrika/uzun.py`, step=uzun): yatay 1920x1080, 6-7 bölüm, Wikimedia + AI (bütçe `FABRIKA_UZUN_AI_MAX`=12) görseller, bölüm bölüm Gemini/edge seslendirme, ffmpeg Ken Burns + bölüm kartı (Pillow), müzik karışımı. Kanala yüklemez: şifreli release + Telegram 480p önizleme. `imggen.generate(size=)` eklendi.
- [2026-12-01] Ritim profilleri (`standartlar.RITIMLER`: sakin/dengeli/enerjik/gerilim): kinetik katman, sahne geçişi (`gecis_s`), SFX kazancı, 3D kamera yaklaşması ve müzik temposu konuya göre; senaryo `ritim` seçer, yoksa seri varsayılanı; sayılar videoya göre ±%20. Profil yoksa eski değerler aynen. Test: sakin videoda hareket ~yarıya iniyor.
- [2026-12-02] Yavaş görsel sağlayıcıda (Cloudflare kotası bitti) puanı yükselmeyen öz denetim düzeltmesi atlanır (`FABRIKA_REVIEW_SLOW=0` eski yol); `fabrika/review_stall.py`, `imggen.slow`. Sayfa: `history/gelisim-gunlugu`.
- [2026-12-03] Yavaş görsel sağlayıcıda kalite kapısı 1 puanlık açığı tolere eder, yeni fikir yeniden denemesi atlanır (`FABRIKA_GATE_SLOW=0` eski yol); `fabrika/review_stall.py`. Sayfa: `history/gelisim-gunlugu`.
- [2026-12-04] Çalışma kayıtları incelendi (hareket kalite kontrolü sürekli başarısız, kod değişmedi). Sayfa: `history/gelisim-gunlugu`.
- [2026-12-05] Gemini TTS: cümle arası sessizlik yoksa kesim metin oranına göre (edge-tts yedeğine düşmez; `FABRIKA_TTS_CUT_FALLBACK=0` eski yol); `fabrika/tts.py`. Sayfa: `history/gelisim-gunlugu`.
- [2026-12-06] Çalışma kayıtları incelendi (hepsi başarılı, kod değişmedi). Sayfa: `history/gelisim-gunlugu`.
- 2026-12-07: gelisim-gunlugu'na ses düzeltme (FABRIKA_SES_FIX_LIMIT) ve Actions bulguları eklendi.
- [2026-12-08] Çalışma kayıtları ve araştırma incelendi (hepsi başarılı, hareket denetimi sürüyor, kod değişmedi). Sayfa: `history/gelisim-gunlugu`.
- 2026-12-09: [[sinema-belgesel]] sayfası eklendi (Pexels stok video, sinema görünümü, günde 2 belgesel).
- [2026-12-11] Görüntü kalitesi: 10 Ara öğleden sonra `CLAUDE_CODE_OAUTH_TOKEN` iptal edildi; stok seçimi ilk Pexels adayına düştü (ilgisiz çekim), 11 Ara'da fikir üretimi hep başarısız olup 10 sn'lik görselsiz yedek şablon çıktı. Claude başarısız olunca aynı istek (görselli/web dahil) Gemini metin modeline gider (`fabrika/llm_gemini.py`, `FABRIKA_LLM_GEMINI=0` eski yol). Otomatik fotoğraf önerisinde tek başına "dünya"/"earth" artık Apollo 17 Dünya fotoğrafı eklemiyor. Sayfa: `history/gelisim-gunlugu`.
- [2026-12-11] Ücretsiz görsel yükseltmesi (Serhat seçti): AI görseller FLUX.1 schnell (kare, kırpılınca bulanık) yerine FLUX.2 klein 4B, 864x1536 dikey (`fabrika/imggen.py`, eski yol `FABRIKA_CF_IMG_MODEL=@cf/black-forest-labs/flux-1-schnell`); uzay aramalarında Commons'ta yoksa NASA arşivi (`photos.nasa_find`, `FABRIKA_NASA=0` kapatır). Sayfalar: `subsystems/illustrasyonlar`, `subsystems/gorseller`.
- [2026-12-12] Radar 12 Ara'da `OAuth token revoked` ile düştü (10 Ara'dan beri aynı iptal). Radar Claude düşerse Gemini + Google arama ile çalışır (`radar._claude`, `radar.yml` GEMINI_API_KEY). Telefondan yenileme (`claude-auth` iş akışı) yeni anahtarı artık şifreli depoya yazar (`fabrika/claude_creds.py`); GitHub secret'ına elle yapıştırma gerekmez, `ideas._claude_cli` ve radar önce depodakini kullanır.
- 2026-12-13: [[rekor-rakipler]] sayfası eklendi (rakip outlier taraması).
- [2026-12-14] Müdür turu: senariste giden "en iyi / en kötü" listesi günlük izlenme yerine 48 saat+ videoların toplam izlenmesi ve geçilmeyen oranıyla sıralanır; 50 izlenme altı (dağıtılmamış) videolar kötü örnek sayılmaz; rapora ve `perf_table`'a dağıtım özeti (`analytics.learn_score`, `distribution`). Sayfa: `subsystems/kanal-analizi`.
- [2026-12-15] Müdür turu: İngilizce kanalın sinema bölüm başlıkları Türkçe büyük harf kuralıyla çiziliyordu ("RİSES"); `engine.html` `UP()` videonun diliyle büyütür. 12-14 Ara dağıtım ölçümü ve açık bulgular yazıldı. Sayfalar: `subsystems/sinema-belgesel`, `subsystems/kanal-analizi`.
- [2026-12-16] Müdür turu: günlük rapora ve `perf_table`'a biçim (belgesel / önceki tarz), yayın saati ve abone hızı karşılaştırması (`analytics.breakdown`, `pace_line`, `tests/test_breakdown.py`). 16 Ara ölçümü: belgeselde geçilmeyen oran %25 (önce %33), 13:00 ve 18:30 slotları zayıf. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-18] Müdür turu: `main._due` kotayı `made_today` ile sayar; düşük puanlı (yayınlanmayan) videonun yerine sonraki çalışmada yenisi üretilir (14 ve 17 Ara'da gün 4 videoyla kapanmıştı), `tests/test_slots.py`. 18 Ara ölçümü: Cloudflare 429 tek videoyu düşürüyor, 18:30 ve 13:00 slotları zayıf, İngilizce kanal ölçülmüyor. Sayfalar: `architecture/calisma-akisi`, `subsystems/kanal-analizi`.
- [2026-12-19] Müdür turu: açılış A/B testi. Belgesel videolar sırayla hızlı / sakin açılır (`belgesel.opening_mode`, `apply_opening`, `engine.html` `cineOpen`, `channels.yaml` `acilis_test`); sonuç raporda "🎬 Açılış testi" (`analytics.opening`), `tests/test_acilis_testi.py`. 19 Ara ölçümü: 16-18 Ara medyan 173 (önceki hafta 446), 18:30 slotunda 7 videonun 3'ü 5 izlenme. Sayfalar: `subsystems/sinema-belgesel`, `subsystems/kanal-analizi`.
- [2026-12-19] İngilizce kanalda otomatik yayın açıldı (Serhat'ın kararı): `channels.yaml` `promptlab_en.auto_publish: true`, `tests/test_en_kanal.py`. Sayfa: `subsystems/kanal-yapisi`.
- [2026-12-20] Müdür turu: İngilizce kanal (PromptLab Facts) ölçüme alındı. `analytics.collect_others` ana kanal dışındaki kanalların izlenme ve abone verisini `meta["perf_other"]`e yazar; rapora "🌍" satırları, `perf_table`'a `PERF_DIGER` satırları (`tests/test_diger_kanal.py`). Öteki kanalda gizleme ve Türkçe seri taraması çalışmaz. 20 Ara ölçümü: 17-18 Ara'da 900'ü geçen video yok, 18:30 slotu 6 günün 4'ünde ölü. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-21] Müdür turu: ölü videoların YouTube tarafındaki teknik durumu ölçüme alındı (`analytics.tech`, `tech_lines`, `perf_table` `PERF_TEKNIK` ve dolu `süre` sütunu, `tests/test_teknik.py`). İlk sonuç: ölü 5 ve dağıtılan 32 videoda işaret yok, süre medyanı aynı (31 sn). 21 Ara ölçümü: 18:30 slotu 9 videoda medyan 57, öz puan ile izlenme korelasyonu -0,04. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-21] Yayın planı denemesi (Serhat onayladı): Türkçe kanal bir hafta günde 4 video, slotlar 13:00 / 15:30 / 18:00 / 20:00 (`channels.yaml`). Neden: 12-20 Ara'da ölen (50 altı) videoların hepsi sonraki yüklemeden ≤1,5 saat önce çıkmıştı; 18:30 slotu 48 saat+ 7 videoda medyan 155, 3 ölü. Etki ~29 Ara'da ölçülecek. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-22] Müdür turu: belgesel videolarda render edilen gerçek çekim sahnesi sayısı ölçüme alındı (`analytics.footage`, `footage_groups`, kuyruk kaydında `real` / `shots`, rapor satırı "🎥 Gerçek çekim", `perf_table` `gerçek` sütunu, `tests/test_gercek_cekim.py`; #103 + #104). Neden: 21 Ara'nın 5 Türkçe videosunda öz denetim bütün stok sahneleri sildi, videolar gerçek çekimsiz çıktı. İlk sürüm yayınlanan videoda boş kaldı (spec kuyruktan siliniyor), sayı üretim anında kayda alındı. 22 Ara ölçümü: 17-21 Ara medyan 103 (12-16 Ara 347), İngilizce kanalda 15 saatte 761. Sayfalar: `subsystems/kanal-analizi`, `subsystems/sinema-belgesel`.
- [2026-12-22] Türkçe belgesel en az 4 gerçek çekim planı (Serhat onayladı: "Şimdi 4-6 çekime geç"): `belgesel.min_stock` / `stock_rule` / `keep_stock`, `FABRIKA_MIN_STOCK=0` eski yol, `tests/test_min_stock.py`. 29 Ara ölçümü artık iki değişikliği birlikte görür. Sayfalar: `subsystems/sinema-belgesel`, `subsystems/kanal-analizi`.
- [2026-12-22] İkiz video (Serhat: "aynı videoları kullansak ya"): `fabrika/ikiz.py`, `ikiz: true` (promptlab_en). Sayfa: `subsystems/ikiz-video`.
- [2026-12-22] İkiz video iki yönlü ve yarı yarıya (Serhat: "hangisi iyi gidiyorsa diğerini ona uydur, fifty fifty"). Sayfa: `subsystems/ikiz-video`.
- [2026-12-23] Müdür turu: Cloudflare kota 429'u geçici çıktı (22 Ara: 33 görselden sonra geldi, 30 dk sonra aynı gün 42 görsel daha üretildi; 15-22 Ara'da her gün tek videonun görselleri Pollinations'a düştü). `imggen` hatadan 120 sn sonra Cloudflare'i yeniden yoklar (`cf_retry_due`, `FABRIKA_CF_RETRY_S=0` eski yol, `tests/test_illus.py`). 23 Ara ölçümü: 20-22 Ara medyan 85 (13-19 Ara 261), İngilizce kanalda 16 saatte 877. Sayfalar: `subsystems/illustrasyonlar`, `subsystems/kanal-analizi`.
- [2026-12-24] Müdür turu: `claude -p --max-turns 1` 23 Ara'da 7 üretimin 3'ünde "Reached max turns" verip isteği `gemini-flash-lite`'a düşürdü (17-21 Ara 0, 22 Ara 1); iki Türkçe senaryoyu ve bir öz denetimi flash-lite yazdı. `ideas._claude_cli` tur sınırında üç kat turla bir kez daha Claude'u dener (`_turns`, `tests/test_claude_tur.py`). 24 Ara ölçümü: son 3 günde medyan 87 (önceki hafta 262), 5+ gerçek çekimli üç video 367-823, 3 ve altı beş video 19-92. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-24] Öz denetim gerçek çekimi atmasın: `belgesel.keep_footage` (önceki turun görüntüsü en az 4'e kadar geri konur), puanı düşüren düzeltme geri alınır (`video._render_blueprint`), `tests/test_cekim_koru.py`. Neden: son 14 üretimin 6'sı 1-2 gerçek çekimle çıktı. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-24] Sinema videolarında ölü hava: sahne süresi konuşmanın gerçek bitişine bağlandı (`tts._speech_end`, hook 0,6 sn, orta sahneler 1 sn nefes; `tests/test_olu_hava.py`). Neden: soru 2,0-2,4 sn'de bitiyor, ekran 4-4,7 sn'ye kadar sessiz kalıyordu; 35 dağıtılan videoda izlenme ile "kaydırmayan" oranı Spearman 0,41, ortalama izlenme yüzdesi -0,03. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-24] Yatay 4K stok adayları (`stock._file_yatay`, `_yatay_n`, `tests/test_yatay_stok.py`): arama yalnız dikey video kabul ediyordu, uzay ve bilim sorguları boş dönüyordu ("astronaut spacewalk earth"). `stok_ara` artık fabrikanın gerçek adaylarını gösterir. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-24] Açılış ligi ve 8 adaylı açılış yarışı (`analytics.acilis_ligi`, `learn_block`, `ideas._yaris`, `tests/test_acilis_yarisi.py`); İngilizce kanalın yazarı ilk kez kendi izleyici verisini görüyor. Deneme videolarının da kare kartı çıkıyor (`main._kart`). Sayfa: `subsystems/kanal-analizi`.
- [2026-12-24] İkiz seçimi 24 saat yerine 12 saatte (`ikiz.MIN_YAS_S`): ölçüm günde bir sabah yapıldığı için eşiği geçen video bir gün bekliyordu. Sayfa: `subsystems/ikiz-video`.
- [2026-12-24] "Stokta bol konu" kuralı Türkçe belgesel isteminde yoktu, eklendi (`ideas._stock_topics`); uzay konuları çekimi olan görüntülerle sınırlandı; açılış yarışında 8 ayrı konu şartı; deneme adımı üretimle aynı seri ve gündem ayarını kullanır; Telegram video yüklemesi 3 kez dener. `tests/test_konu_stok.py`. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] İlk kare sorunun sonucunu göstersin (senaryo ve denetçi istemi) ve sinema renk ayarı aydınlatıldı (`engine.html` filtre 1.08/1.06, vinyet 0,35, üst geçiş hafif). Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] Sahne sınırı gerçek kelime zamanından (`tts._cuts_from_words`), bölüm başlığı 34 → 46 px, belgeselde soru olmayan başlık bir kez geri çevrilir. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] `preview` adımı `inputs.arg` ile kanal seçer (ör. `promptlab_en`). Sayfa: `calisma-akisi`.
- [2026-12-25] İngilizce belgeselde de en az 4 gerçek çekim (`ideas._cinema_note`, `_blueprint_idea`); soru olmayan başlık yerine açılış sorusu (`ideas.soru_baslik`). `tests/test_soru_baslik.py`. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] Düz Claude isteklerinde araçlar kapalı (`--tools ""`, görselde yalnız `Read`): tur sınırına takılıp flash-lite'a düşme kökten çözülür. İngilizce konu tekrarı kontrolüne boş sözcükler eklendi. `tests/test_claude_tur.py`.
- [2026-12-25] Öz denetim: puanla, bir kez düzelt, yeniden puanla; yayınlanan sürüm her zaman puanlanan sürüm (`review_rounds` varsayılan 2). Neden: 8 üçüncü puanın hiçbiri ikinciyi geçmedi, her tur 3-5 görsel kotası harcıyor. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] Yöntem kıyası (`analytics.nesil_groups`, kuyrukta `nesil` / `hook_real`, `tests/test_nesil.py`): 25 Ara gecesinin değişiklikleri izleyicide işe yaradı mı, rapor kendisi gösterir; İngilizce kanal için de. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-25] Konu havuzu (`ideas.HAVUZ`, `havuz_guncelle`, `meta["havuz"]`, `tests/test_konu_havuzu.py`): yarışta 65+ alıp yapılmayan açılışlar kanal başına 15 soruya kadar birikir ve sonraki yarışa girer. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-25] Açıklamadaki çekim kaynakları yalnız son hâlde ekranda olan çekimler (`video.kaynak_yaz`, sahnede `_credit`); eskiden her düzeltme turunun kaynakları birikiyordu. `tests/test_cekim_koru.py`.
- [2026-12-25] Yayın sırası: önce güncel yöntemin videoları (`main.yayin_sirasi`), eski yöntemle üretilip bekleyenler yedek kalır. `tests/test_nesil.py`. Sayfa: `calisma-akisi`.
- [2026-12-25] Açılıştaki yapay görselde kamera yaklaşması 1,8 kat (`engine.html` `cineCamera`, `cineShot`). Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] Altyazı kelimesi metindeki sırasıyla sahnesine bağlanır, sahne sınırı en uzun sessizlik (`tts._cuts_from_words`, `_assemble`); başlık yarışı kazanan açılış sorusu (`ideas.soru_baslik`). `tests/test_olu_hava.py`, `tests/test_soru_baslik.py`.
- [2026-12-25] Belge eşitleme: seslendirme, ikiz-video, calisma-akisi.
- [2026-12-25] Geçmiş sahnesi için seçilmiş çekim de korunur (`belgesel.keep_footage`); eski film görünümü yalnız insanlık tarihine (`ideas._cinema_rules`). `tests/test_cekim_koru.py`. Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] Açılış görseli iki adaydan seçilir (`illus.kanca_sec`, yalnız Cloudflare varken, `tests/test_kanca_sec.py`). Sayfa: `subsystems/sinema-belgesel`.
- [2026-12-25] YPP'ye uzaklık ölçümü (`analytics.views90`, `ypp_line`, `meta["ypp"]`, `tests/test_ypp.py`): son 90 günün nitelikli izlenmesi ve abone, reklam geliri eşiğine göre; raporda ve `perf_table`'da "💰 YPP". 25 Ara ölçümü eklendi. Sayfa: `subsystems/kanal-analizi`.
- [2026-12-25] Düşük puanla yayınlanmayan konu bir kez daha denenebilir (`main.yapilan_basliklar`); senaryo 5-6 stok sorgusu ister, 1-2si bulunamayınca en az 4 kalsın (`belgesel.stock_rule`). `tests/test_nesil.py`.
- [2026-12-26] İkiz video alan kanalda aynı konu varsa yapılmaz (`ikiz.basliklar`, `ikiz.cevir(mevcut=)`, `tests/test_ikiz.py`): 25 Ara'da İngilizce kanala bir gün arayla iki tuz videosu çıkmıştı (ikincisi 14 saatte 1 izlenme). 26 Ara ölçümü eklendi. Sayfa: `subsystems/ikiz-video`, `subsystems/kanal-analizi`.
