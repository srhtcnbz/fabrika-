---
title: Kanal analizi ve izleyiciden öğrenme
type: subsystem
created: 2026-11-21
updated: 2026-12-14
sources:
  - code: fabrika/analytics.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: fabrika/yt_auth.py
  - code: tests/test_learning_signal.py
verified_at: bb9ad70
---

# Kanal analizi

Amaç kanalın büyümesi (YPP eşiği: abone + nitelikli Shorts izlenmesi). Bu yüzden ölçü Claude'un öz puanı değil, gerçek izleyici.

- `fabrika/analytics.py` `collect`: kuyruktaki yüklenmiş videoların izlenme/beğeni/yorum sayıları (Data API) ve kanal abone sayısı;
  izinler yeterliyse Analytics API'den ortalama izleme yüzdesi/süresi, kazanılan abone ve izlenip geçilmeme oranı (`engagedViews`).
- `run`: günde bir kez (`review` adımı, TR 12:00 sonrası) `meta["perf"]`, `meta["subs_hist"]` yazar, Telegram'a rapor gönderir. `/rapor` ya da `step=report` zorlar.
- `prompt_block`: 48 saatini doldurmuş videolardan en iyi ve en kötü 3'ünü fikir istemine "GERÇEK İZLEYİCİ VERİSİ" olarak ekler (`ideas.PERF`).
  Sıra `learn_score` ile: toplam izlenme x (1 + izlenip geçilmeyen oran). 6'dan az doymuş video varsa en az 24 saatlik videolara düşer.
- `distribution` / `distribution_line`: 48 saatini dolduran videoların kaçı hiç dağıtılmadı (50 izlenme altı), kaçı 900'ü ve 1500'ü geçti.
  Günlük raporda "🚦 Dağıtım" satırı, `step=perf_table` çıktısında `PERF_OZET` satırı.
- Her kuyruk kaydı artık `theme`, `voice`, `format`, `published_at` taşır: hangi tema/ses/kalıbın tuttuğu ölçülebilir.

> ⚠️ Videoları günlük izlenmeyle (`per_day`) sıralama: Shorts izlenmesi ilk 1-2 günde doyuyor (14 Ara, 27 video: izlenme ile yaş korelasyonu -0,11),
> bu yüzden günlük izlenme yalnız videonun yaşını ölçer. 14 Ara'ya kadar senariste "en iyi" diye hep dünkü videolar, "en kötü" diye
> kapak yüzünden hiç dağıtılmayan videolar gidiyordu. Karşılaştırmayı 48 saat+ videoların toplam izlenmesiyle yap. `series.stats` ve
> rapor sıralaması hâlâ `per_day` kullanıyor (yayın planı seri seçimini devre dışı bıraktığı için dokunulmadı).

> ⚠️ 50 izlenme altında kalan video içerik değil dağıtım sorunudur (kapak, yükleme anı...). Onu "kötü örnek" diye senariste verme:
> 8 Ara'da kapak yüzünden ölen üç tarih videosu seriyi haksız yere en kötü gösterdi.

> ⚠️ Analytics API `yt-analytics.readonly` izni ister. Eski YouTube anahtarlarında bu izin yok; `/youtube` ile yenilenen anahtar
> (`fabrika/yt_auth.py` `SCOPE`) bu izni de ister. Cihaz akışı izni reddederse yalnızca yükleme izniyle devam eder.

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

## 14 Ara ölçümü: kanal ilk dağıtım basamağında takılı

48 saatini dolduran 37 videonun 10'u hiç dağıtılmadı, 14'ü 900'ü geçti, yalnız 1'i 1500'ü geçti (en iyi 1.707). Dağıtılan videolar ~1.000 izlenmede
duruyor: YouTube ilk deneme kitlesinden sonra videoyu büyütmüyor. Dağıtılan 27 videoda izlenme ile izlenip geçilmeyen oran +0,43, ortalama izlenme
yüzdesi -0,17 korelasyon veriyor; kanal ortalaması geçilmeyen %33 (en iyi iki video %45 ve %52). Kaldıraç açılış: ilk saniyede kaydırılmamak.
İngilizce kanalın (`facts_yt`) verisi henüz toplanmıyor: `collect` yalnız `demiryolu_yt` için çalışır (unverified: orada yayınlanmış video yok).
