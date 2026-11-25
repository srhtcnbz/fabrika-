---
title: Kanal analizi ve izleyiciden öğrenme
type: subsystem
created: 2026-11-21
updated: 2026-11-21
sources:
  - code: fabrika/analytics.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: fabrika/yt_auth.py
verified_at: a631356
---

# Kanal analizi

Amaç kanalın büyümesi (YPP eşiği: abone + nitelikli Shorts izlenmesi). Bu yüzden ölçü Claude'un öz puanı değil, gerçek izleyici.

- `fabrika/analytics.py` `collect`: kuyruktaki yüklenmiş videoların izlenme/beğeni/yorum sayıları (Data API) ve kanal abone sayısı;
  izinler yeterliyse Analytics API'den ortalama izleme yüzdesi/süresi, kazanılan abone ve izlenip geçilmeme oranı (`engagedViews`).
- `run`: günde bir kez (`review` adımı, TR 12:00 sonrası) `meta["perf"]`, `meta["subs_hist"]` yazar, Telegram'a rapor gönderir. `/rapor` ya da `step=report` zorlar.
- `prompt_block`: en az 24 saatlik videolardan en iyi ve en kötü 3'ünü fikir istemine "GERÇEK İZLEYİCİ VERİSİ" olarak ekler (`ideas.PERF`).
- Her kuyruk kaydı artık `theme`, `voice`, `format`, `published_at` taşır: hangi tema/ses/kalıbın tuttuğu ölçülebilir.

> ⚠️ Analytics API `yt-analytics.readonly` izni ister. Eski YouTube anahtarlarında bu izin yok; `/youtube` ile yenilenen anahtar
> (`fabrika/yt_auth.py` `SCOPE`) bu izni de ister. Cihaz akışı izni reddederse yalnızca yükleme izniyle devam eder. `youtube.force-ssl` (yorum yazma) cihaz akışında `invalid_scope` olur; Web/Desktop yönlendirmeli OAuth gerekir.

> ⚠️ `git commit -a` yeni dosyaları eklemez: `analytics.py` ilk seferde commit'e girmedi ve main bir çalışma boyunca ImportError verdi.
> Yeni modül eklerken `git add` et.

> ⚠️ İzin tek başına yetmez: Google Cloud projesinde **YouTube Analytics API** ayrıca etkinleştirilmeli, yoksa sorgu
> 403 "has not been used in project ... or it is disabled" döner. Hata nedeni log'da "analiz sorgusu olmadı" satırında.

## Her videonun gelişimi

- Her kuyruk kaydı `engine` (GITHUB_SHA) taşır. Günlük rapordaki **gelişim tablosu** (`analytics.progress`) son 7 videoyu sırayla gösterir:
  öz puan, günlük izlenme, izlenme oranı, 🏆 rekor işareti ve o videodan önce motora giren yenilikler (GitHub compare API'sinden commit başlıkları).
  Sonunda "son video şimdiye kadarki en iyi mi?" hükmü var.
- **Kalite kapısı** (`fabrika/main.py` generate, `fabrika/video.py` `LowScore`): öz denetim puanı son 5 videonun en iyisinin 1 puan altından
  düşükse render edilmeden fikir bir kez yenilenir; zayıf yönler yeni denemeye not olarak verilir.

> ⚠️ Öz puan Claude'un kendi değerlendirmesidir; asıl ölçü 24 saat sonraki gerçek izlenmedir. İkisi çelişirse izleyiciye inan.
