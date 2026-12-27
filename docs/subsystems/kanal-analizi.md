---
title: Kanal analizi ve izleyiciden öğrenme
type: subsystem
created: 2026-11-21
updated: 2026-12-27
sources:
  - code: fabrika/analytics.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: fabrika/yt_auth.py
  - code: tests/test_learning_signal.py
  - code: tests/test_breakdown.py
  - code: tests/test_acilis_testi.py
  - code: tests/test_diger_kanal.py
  - code: tests/test_teknik.py
  - code: tests/test_gercek_cekim.py
  - code: tests/test_claude_tur.py
  - code: tests/test_ypp.py
verified_at: b65dc07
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
- `breakdown` / `breakdown_lines` (16 Ara): 48 saatini dolduran Fabrika videolarını biçime (belgesel / önceki tarz) ve Türkiye yayın saatine göre gruplar:
  medyan izlenme, 900'ü geçen, ölü (50 altı) ve dağıtılanlarda ortalama geçilmeyen oran. Günlük raporda "🎬 Biçim" ve "🕐 Yayın saati" satırları,
  `step=perf_table` çıktısında `PERF_KIYAS`. `collect` her videoya `belgesel` ve `pub_h` (YouTube yayın anının TR saati) yazar. 3 videodan küçük grup gösterilmez.
- `opening` (19 Ara): açılış A/B testinin kolları (`acilis`: hizli / sakin), 48 saatini dolduran videolarda `_group` özeti; kol başına 3 video dolmadan satır çıkmaz. Ayrıntı [[sinema-belgesel]].
- `pace_line`: `meta["subs_hist"]` içinden son 7 günün abone farkı, günlük hız ve sıradaki eşiğe (500, sonra 1000) bu hızla kaç gün kaldığı ("📈 Abone hızı").
- Her kuyruk kaydı artık `theme`, `voice`, `format`, `published_at` taşır: hangi tema/ses/kalıbın tuttuğu ölçülebilir.
- `collect_others` / `other_lines` (20 Ara): ana kanal dışındaki, YouTube hesabı tanımlı kanallar (şu an `promptlab_en` → `facts_yt`) aynı `collect` ile
  ölçülür ve `meta["perf_other"][kanal]` altına yazılır (`perf`, `subs`, `subs_hist`, `at`). Günlük raporda "🌍 promptlab_en" satırları (abone, video sayısı,
  toplam izlenme, dağıtım özeti, en çok izlenen 3 video), `step=perf_table` çıktısında `PERF_DIGER` ve `PERF_DIGER_OZET` satırları.
  24 Ara'dan beri senariste de verilir (aşağıda "Yazara verilen izleyici verisi").

- `tech` / `tech_lines` (21 Ara): `collect` her videoya süreyi (`dur`, sn) ve YouTube'un kendi bildirdiği işaretleri (`tech`: yükleme işlenmedi/reddedildi,
  herkese açık değil, çocuklara özel, bölge engeli, yaş kısıtı, SD) yazar; `videos.list` bunun için `contentDetails` parçasını da ister (kota aynı, 1 birim).
  `step=perf_table` çıktısında `PERF_TEKNIK` (ölü ve dağıtılan videolarda işaret sayısı, süre medyanları) ve dolu `süre` sütunu; günlük rapora yalnız işaretli video varsa girer.
  İşaret yok = API'nin gösterdiği bir engel yok demek; (unverified) telif talebi ya da YouTube'un iç değerlendirmesi burada görünmeyebilir.

- `footage` / `footage_groups` (22 Ara): videonun render edilen hâlinde (öz denetimden sonra) kaç sahne gerçek hareketli çekim (`frames` taşıyan hook/illus/outro sahnesi).
  `main.generate` sayıyı üretim anında kuyruk kaydına `real` / `shots` diye yazar ve günlüğe `gerçek çekim: k/n sahne` basar; `collect` bunu videoya taşır.
  Günlük raporda ve `PERF_KIYAS`'ta "🎥 Gerçek çekim (48 saat+, belgesel)" satırı (hiç yok / 1-2 sahne / 3+ sahne; tek grup da yazılır), `perf_table`'da `PERF` ve `PERF_DIGER` satırlarının `gerçek` sütunu (ör. `0/6`).
  Ölçüm 22 Ara üretimiyle başlar; önceki videolarda sütun boştur. Neden kuruldu: [[sinema-belgesel]].

- `views90` / `ypp_line` (25 Ara): Analytics API'den kanalın son 90 gündeki toplam ve nitelikli (`engagedViews`) izlenmesi; `meta["ypp"]` ve
  `meta["perf_other"][kanal]["ypp"]` altına yazılır. Günlük raporda ve `step=perf_table` çıktısında "💰 YPP" satırı (`PERF_YPP`, `PERF_DIGER_YPP`): abone / 1.000 ve
  izlenme / 10 milyon (reklam geliri), ayrıca ara basamak (500 abone + 3 milyon; üyelik ve Süper Teşekkür açar, reklam payı vermez). `tests/test_ypp.py`.
  Eşikler 25 Ara'da YouTube Yardım sayfalarından doğrulandı (ext: support.google.com/youtube/answer/72851 ve 13429240). (unverified) YouTube'un "nitelikli Shorts izlenmesi"
  sayımı `engagedViews` ile birebir aynı olmayabilir; Studio'daki "Kazanç" sekmesi kesin sayıyı gösterir.

> ⚠️ `views90` kanal toplamını sorar (video boyutu yok): kanala uzun video yüklenirse sayı Shorts dışı izlenmeyi de içerir ve YPP'nin Shorts koşulu için
> yanlış olur; o zaman sorguya `creatorContentType==shorts` süzgeci gerekir. `collect` dönüşünü (perf, subs) değiştirme: `collect_others` ve testler bu ikiliye bağlı,
> yeni kanal düzeyi ölçüm ayrı işlev olarak eklenir.

> ⚠️ `review()` yayınlanan ya da reddedilen videonun `spec`'ini kuyruktan siler ("kuyruğu şişirme", `main.py` review sonu). Yayınlanmış bir video hakkında
> `it["spec"]`'ten bir şey ölçmeye çalışma: #103 gerçek çekimi oradan saydı, birleştirdikten sonraki `perf_table`'da sütun bütün videolarda boş geldi (#104 düzeltti).
> Sonradan ölçülecek her şey üretim anında kuyruk kaydına ayrı, küçük bir alan olarak yazılmalı (`acilis`, `real`, `shots` gibi).

> ⚠️ `collect(account, channel)` öteki kanalda gizleme (`prune`) ve seri taraması (`sweep`) YAPMAZ: ikisi de `channels.yaml` içindeki ilk kanalın
> ayarını ve Türkçe seri listesini kullanır; koşulsuz çalışırsa İngilizce kanalda Türkçe adlı oynatma listeleri açar. Öteki kanal için yeni bir
> yan etki eklerken `channel is None` koşulunu koru. Öteki kanalın verisi `meta["perf"]`e karışmamalı: senaristin "ne tuttu" listesi, seri seçimi
> ve budama oradan okur.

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

## 15 Ara ölçümü: ölü video azaldı, "yarım dağıtım" çıktı

Son 3 günün 15 videosu (12-14 Ara, hepsi belgesel) ile önceki haftanın 25 videosu (5-10 Ara) karşılaştırıldı (`step=report` + `step=perf_table`):

| | 5-10 Ara (25) | 12-14 Ara (15) |
|---|---|---|
| hiç dağıtılmayan (50 altı) | 9 (%36) | 2 (%13) |
| 900'ü geçen | 11 (%44) | 4 (%27) |
| 100-700 arasında kalan | 4 | 8 |
| medyan | 509 | 329 |

14 Ara videoları ölçümde 14-21 saatlikti; 13 Ara videoları 22 saatte ya 900'e çıktı ya yerinde saydı, yani tablo biraz iyileşebilir ama yön değişmez.
Kapak kapatılınca ölü video azaldı; yerine 130-450 izlenmede duran bir küme geldi. Geçilmeyen oranı düşük olanlar burada (12 Ara: %14,7 → 152, %21,8 → 247;
%30,9 → 1.008, %38,3 → 1.046).

- (unverified, küçük örnek) Tutanlar somut ve kısa sorular: "Dünyanın en büyük çölü hangisi?", "Gece göğünün en parlak cismi hangisi?", "Soğan seni neden ağlatıyor?".
  Tutmayanlar "X değil! Peki hangisi?" (132, 445, 14, 2: dört denemede 900'ü geçen yok) ve tarihli Gökyüzü Takvimi başlıkları (233, 247, 329; yalnız 10 Ara'daki 993).
- (unverified, küçük örnek) Yayın saati: 5 Ara'dan beri 20:00 slotundaki en az 38 saatlik 4 videonun 4'ü 900'ü geçti (1.050, 1.401, 1.008, 925); 18:30 slotunda 6'da 2,
  13:00 slotunda 6'da 2. 2-4 Ara'da 20:00 slotu 143 ve 239 almıştı. Slot bazında ölçüm kurulu değil: `perf_table` yayın saatini yazıyor ama özetlemiyor.

## 16 Ara ölçümü: belgesel biçiminde geçilmeyen oran düştü, 13:00 ve 18:30 slotları zayıf

`step=report` + `step=perf_table` (16 Ara 09:50 TR), 48 saatini dolduran Fabrika videoları:

| | video | medyan | 900+ | ölü | geçilmeyen (dağıtılanlar) |
|---|---|---|---|---|---|
| belgesel (10-13 Ara) | 12 | 444 | 5 | 2 | %25,3 |
| önceki tarz (4-10 Ara) | 25 | 635 | 11 | 8 | %32,5 |

| yayın saati (TR) | video | medyan | 900+ | ölü | geçilmeyen |
|---|---|---|---|---|---|
| 13:00 | 6 | 134 | 2 | 3 | %22,9 |
| 14:30 | 11 | 446 | 2 | 2 | %30,4 |
| 16:30 | 9 | 992 | 5 | 2 | %29,7 |
| 18:30 | 6 | 152 | 2 | 3 | %22,7 |
| 20:00 | 4 | 1.053 | 4 | 0 | %37,7 |

- Dağıtılan 27 videoda izlenme ile geçilmeyen oran korelasyonu +0,56 (14 Ara'da +0,43). Belgesel videolarda bu oran ~7 puan düşük; render günlüklerinde
  belgesel videoların ilk saniye hareketi 1,1-3,2 (eşik 8; sinema modunda yalnız uyarı). (unverified) Neden-sonuç değil: aynı günlerde konu ve başlık kalıbı da değişti,
  önceki tarzın ölüleri 8 Ara kapak sorununu içeriyor.
- (unverified, küçük örnek) 13:00 ve 18:30 slotlarından sonraki yükleme 1,5 saat sonra geliyor; 16:30'dan sonraki 2 saat, 20:00'den sonraki ertesi gün.
  Slot sayısı ve saatleri Serhat'ın kararı; bu tablo o karar için birikiyor.
- Son 3 gün (13-15 Ara, 15 video; 14-15 Ara videoları 14-45 saatlik, oran verisi yok): medyan 384, 900'ü geçen 3, 100-700 arası 9, ölü 1 (14 Ara 18:31, 2 izlenme).
- 15 Ara'da Cloudflare 429 yalnız günün 2. videosunda görüldü, sonraki beş üretimde görseller yine Cloudflare'den geldi.
- İngilizce kanal: 14 ve 15 Ara'nın 4 videosu onay bekliyor, kanalda yayınlanmış video yok (0 abone).

## 18 Ara ölçümü: Cloudflare 429 tek videoyu düşürüyor, 18:30 ve 13:00 slotları hâlâ zayıf

`step=report` + `step=perf_table` (18 Ara 09:55 TR). Abone 51, 7 günde +9; 48 saatini dolduran 40 videoda 900'ü geçen 12, 1500'ü geçen yok, ölü 10, medyan 377.

| | video | medyan | 900+ | ölü (50 altı) |
|---|---|---|---|---|
| 12-14 Ara | 15 | 386 | 5 | 2 |
| 15-16 Ara (38-69 saatlik) | 10 | 306 | 3 | 0 |

- 17 Ara (14-21 saatlik, henüz doymadı): 85, 319, 156, 4, 58. 18:31 videosu 15 saatte 4 izlenme: 18:30 slotunda 48 saat+ 7 videonun 3'ü ölü (medyan 155), 13:00 slotunda 6 videonun hiçbiri 900'ü geçmedi;
  16:30 (8 videoda 4) ve 20:00 (5 videoda 4) 900'ü geçiyor. Slot saatleri Serhat'ın kararı.
- Son 3 günde tutanlar: "Ya buz suda batsaydı?" (1.002, geçilmeyen %33,7), "Mısır tanesi neden patlar?" (995, %32,5), "Satürn'e atlasan nereye basarsın?" (942).
  Tutmayanlar: "Sofradaki muz neden ışıma yapıyor?" (125, %9,8), "Ya kola kutusu Mariana'ya batsaydı?" (164), "Düğümlü ip bir imparatorluğu nasıl yönetti?" (196, %20,1).
  (unverified, küçük örnek) Tutanlar gündelik bir nesne + tek kısa soru; tutmayanlarda soru dolaylı.
- 17 Ara'nın 4. videosunda (14:31 TR) Cloudflare 429 "daily free allocation" verdi, 30 dakika sonraki video yine Cloudflare'den 15 görsel aldı (15 Ara'da da aynısı oldu).
  İlk 429'da o videonun bütün sahneleri Wikimedia fotoğrafına çevriliyor ("görsel kotası bitti"), ilgisiz fotoğraflar geliyor ve video 3/10 alıp yayınlanmıyor.
  (unverified) 429'un neden geçici olduğu bilinmiyor; kısa bekleyip yeniden denemek ölçülmedi.
- Rakip rekorları (17 Ara taraması, TR): ilk 8'in 5'i Türk/Osmanlı tarihi ve savaş anısı, 6'sı 60 saniyeden uzun (64-178 sn). Bizim yayın planında (`channels.yaml` `editorial_cycle`)
  20 videonun 2'si tarih, hepsi ~30 sn. Senarist listeyi görüyor (`ideas.OUTLIER`) ama seriyi yayın planı belirliyor.
- İngilizce kanal: yayınlanmış 1 video var (16 Ara), kuyruğun son 14 kaydında 3 video onay bekliyor. `collect` hâlâ yalnız `demiryolu_yt` için çalışıyor: İngilizce videoların izlenmesi ölçülmüyor.

## 19 Ara ölçümü: son 3 gün geriledi, açılış A/B testi başladı

`step=report` + `step=perf_table` (19 Ara 09:55 TR). Abone 52, 7 günde +10; 48 saatini dolduran 40 videoda 900'ü geçen 12, 1500'ü geçen yok, ölü 6, medyan 387.

| | video | medyan | 900+ | 100-700 | ölü (50 altı) | geçilmeyen |
|---|---|---|---|---|---|---|
| 9-15 Ara | 27 | 446 | 10 | 12 | 3 | %26,1 |
| 16-18 Ara (18 Ara videoları 14-21 saatlik) | 15 | 173 | 1 | 8 | 4 | %26,2 (yalnız 16 Ara) |

- Günlük 900'ü geçen video: 12 Ara 2, 13 Ara 2, 14 Ara 1, 15 Ara 2, 16 Ara 1, 17 Ara 0 (38-45 saatte en iyisi 332), 18 Ara şimdilik 0 (633, 395, 28, 10, 5).
  16 Ara'nın geçilmeyen oranı düşmedi (%26,2); düşen dağıtım. (unverified) Neden bilinmiyor: 13 Ara gecesi senaryo kuralları ve yayın planı değişti, 14 Ara'dan beri bütün başlıklar tek soru kalıbında.
- 12 Ara'dan beri belgesel videolarda izlenme ile geçilmeyen oran korelasyonu +0,65 (23 video). %32 ve üstü 6 videonun 5'i ~1.000'e çıktı; %21'in altındaki 7 videonun 6'sı 310'un altında kaldı (istisna: %20,6 ile 908).
- 18:30 slotu: 12-18 Ara'daki 7 videonun 3'ü 5 izlenmede kaldı (14, 17, 18 Ara); 14:30 ve 16:30 slotlarında aynı günlerde ölü video yok. 18 Ara'da 13:12 (10) ve 20:01 (28) de açılmadı.
  Yükleme yolu bütün slotlarda aynı (`main.publish`, doğrudan herkese açık yükleme); günlüklerde fark yok. (unverified) Neden bilinmiyor. Slot saatleri Serhat'ın kararı.
- 12-18 Ara'nın 45 belgesel render'ında ilk saniye hareketi 0,7-3,2 (tek istisna 13 Ara İngilizce, 9,3): açılışlar arasında fark olmadığı için geçilmeyen oranla ilişkisi geçmiş veriden ölçülemiyor.
  Bu yüzden açılış A/B testi kuruldu ([[sinema-belgesel]]).
- 18 Ara'da 5 Türkçe videonun 4'ünde öz denetim kanca sahnesinin gerçek çekimini "ilgisiz" diye silip yapay zekâ görseline çevirdi; video "gerçek stok çekim" diye başlıyor ama duran görselle açılıyor.
- Cloudflare 429 yine günün 6. videosunda (16:00 TR, İngilizce) geldi: ilk fikir 4/10, kalite kapısı yeni fikir istedi, ikincisi 6/10.
- Rakip rekorları (18 Ara taraması, TR ilk 8): 4'ü Türk/Osmanlı tarihi ve savaş anısı (Mustafa Kemal, Kore Savaşı, Yavuz, Osmanlı-Moğol), 5'i 60 saniyeden uzun (64-178 sn).
  Bizim 16-18 Ara'nın 15 videosunda 1 tarih var, hepsi 28-36 sn. Belgesel isteminde liste "yalnız konu araştırması için" veriliyor (`ideas._documentary_direction`), seriyi yayın planı belirliyor.
- İngilizce kanal: kuyruğun son 14 kaydında 4 video onay bekliyor (17 ve 18 Ara). `main._expire_pending` onay bekleyen videoyu 3 günden sonra reddedip siler: bakılmayan videolar
  üretilip siliniyor. `collect` hâlâ yalnız `demiryolu_yt` için çalışıyor.

## 20 Ara ölçümü: düşüş sürüyor, İngilizce kanal ölçüme alındı

`step=report` + `step=perf_table` (20 Ara 09:55 TR). Abone 55, 7 günde +11; 48 saatini dolduran 40 videoda 900'ü geçen 11, 1500'ü geçen yok, ölü 4, medyan 339.

| gün | izlenmeler (yayın sırasıyla) | 900+ | ölü |
|---|---|---|---|
| 15 Ara | 305, 125, 1.002, 196, 999 | 2 | 0 |
| 16 Ara | 982, 461, 164, 306, 261 | 1 | 0 |
| 17 Ara (62-69 saatlik) | 87, 339, 197, 5, 71 | 0 | 1 |
| 18 Ara (38-45 saatlik) | 11, 841, 454, 11, 411 | 0 | 2 |
| 19 Ara (14-21 saatlik) | 261, 109, 187, 17, 75 | - | - |

- 17 Ara'da geçilmeyen oranı %33 üstü olan iki video (%33,5 → 197, %33,7 → 339) 900'e çıkmadı; 12-16 Ara'da %32 ve üstü 6 videonun 5'i ~1.000'e çıkıyordu.
  Yani son üç günde düşen açılış değil, YouTube'un ilk dağıtımı. (unverified) Neden bilinmiyor.
- 18:30 slotu: 14, 17, 18 Ara videoları 5-11 izlenmede kaldı, 19 Ara videosu 15 saatte 17. 13:00 slotunda 18 Ara videosu 11. Aynı günlerin 14:30, 16:30 ve 20:00 videoları dağıtıldı.
  `collect` `videos.list` çağrısında `status` parçasını istiyor ama kaydetmiyor: ölü videoların yükleme durumu (`uploadStatus`, `privacyStatus`, `rejectionReason`) ve süresi hiç ölçülmedi.
- Açılış A/B testi: ilk gün 19 Ara, kollar sakin 3 / hızlı 2 video; hiçbiri 48 saatini doldurmadı, satır henüz çıkmıyor.
- 19 Ara üretimi: Türkçe 5 üretildi, 5 yayınlandı (öz puan 6, 6, 8, 6, 7). 5 videonun 4'ünde öz denetim yine gerçek çekimi silip yapay zekâ görseline çevirdi (18 Ara'daki gibi).
  4. videoda ilk fikir 5/10 aldı, kalite kapısı yenisini istedi. Cloudflare 429 görülmedi. İngilizce 2 üretildi (6 ve 7 puan); ilkinde stok seçimi JSON hatasıyla ilk adaylara düştü.
- Rakip rekorları (19 Ara taraması, TR ilk 8): 3 hayvan (58-178 sn), 2 Türk tarihi (64-133 sn), 2 pratik "biliyor muydunuz" (20-28 sn), 1 "neden eğri" (45 sn); 4'ü 58 saniyeden uzun.
  Bizim 19 Ara videoları: gökkuşağı, yağmur damlası, Antikythera, baloncuk, pusula; hepsi ~30 sn, 1 tarih, hayvan yok. Durum 18-19 Ara ile aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 19 Ara 15:31'de bekleyen 5 video otomatik onaylandı; 20 Ara sabahı kuyruğun son 14 kaydında 4 video hâlâ "approved" (18 ve 19 Ara), yani yayın üretimin 2-3 gün gerisinden gidiyor
  (günde 2 slot, günde 2 üretim: fark kapanmaz). `publish` yayınladığında günlüğe satır yazmıyor; kaç videonun çıktığı bu tura kadar ölçülemiyordu. Bu turda ölçüm kuruldu (`collect_others`).

- İngilizce kanalın ilk ölçümü (20 Ara 10:10 TR, PR #98 sonrası `step=report` + `step=perf_table`): 0 abone. 19 Ara'da 2 video yayınlandı: 18:01 "What if you never slept tonight?" 16 saatte 2 izlenme,
  20:01 "What if all the bees vanished tomorrow?" 14 saatte 27 izlenme. 16 Ara videosu ("What if you sank to the ocean floor?") 86 saatte 51 izlenme, geçilmeyen %29,4.
  Kanalda Fabrika'dan önce yüklenmiş 3 eski video da var (1-21 izlenme). Kuyrukta 5 video "approved" bekliyor. Yeni kanal henüz dağıtım almıyor; karşılaştırma için 48 saat+ video sayısı yetersiz.

## 21 Ara ölçümü: ölü videolar teknik olarak temiz, öz puan izlenmeyi öngörmüyor

`step=report` + `step=perf_table` (21 Ara 09:50 ve 10:25 TR). Abone 57 (dün 55), 7 günde +11; 48 saatini dolduran 40 videoda 900'ü geçen 10, 1500'ü geçen yok, ölü 5, medyan 306.

| | video | medyan | 900+ | 100-700 | ölü (50 altı) | geçilmeyen |
|---|---|---|---|---|---|---|
| 12-17 Ara | 30 | 284 | 8 | 16 | 3 | %26,6 |
| 18-20 Ara (20 Ara videoları 14-21 saatlik) | 15 | 190 | 2 | 7 | 3 | %28,5 (yalnız 18 Ara) |

| gün | izlenmeler (yayın sırasıyla) |
|---|---|
| 18 Ara (62-69 saatlik) | 11, 1.011, 474, 11, 484 |
| 19 Ara (38-45 saatlik) | 445, 126, 190, 26, 82 |
| 20 Ara (14-21 saatlik) | 561, 1.110, 73, 57, 302 |

- **Teknik durum** (bu turda kurulan ölçüm, `PERF_TEKNIK`): ölü 5 videonun ve dağıtılan 32 videonun hiçbirinde YouTube işareti yok (yükleme "processed", herkese açık, bölge engeli ve
  yaş kısıtı yok, HD); süre medyanı ölü 31 sn / dağıtılan 31 sn. Ölü videoların nedeni yükleme hatası, API'de görünen bir engel ya da süre değil.
- **18:30 slotu**: 12 Ara'dan beri 9 videonun 5'i 60 izlenmenin altında (155, 948, 5, 196, 306, 5, 11, 26, 57; medyan 57). Aynı dönemde öteki slotların medyanı: 13:00 376, 14:30 417, 16:30 248, 20:00 302.
  Tetikleme günlüklerinde fark yok: 18:31 yüklemesi her gün aynı `workflow_dispatch` çalışmasından çıkıyor, yedek `schedule` çalışmalarının saatiyle ölü günler örtüşmüyor.
  (unverified) Neden bilinmiyor; saat mi, günün 4. yüklemesi olmak mı ayırt edilemiyor. Slot saatleri Serhat'ın kararı.
- **Öz puan izlenmeyi öngörmüyor**: 48 saatini dolduran 37 Fabrika videosunda öz puan ile izlenme korelasyonu -0,04 (puan 5: 2 video, medyan ~1.000; 6: 19 video, 197; 7: 14 video, 393; 8: 2 video, 493).
  Geçilmeyen oran ile izlenme +0,42 (32 video). 20 Ara'nın en çok izlenen videosu (1.110, 19 saatte; son 5 günün en iyisi) günün en düşük puanlısı (5/10) ve Cloudflare 429 alan videoydu.
  Kalite kapısı (son 5'in en iyisinin 1 altı) 20 Ara'da ilk videonun fikrini 6/10 diye atıp yenisini üretti (yine 6/10). Kapıya dokunulmadı: görüntü kalitesi Serhat'ın ayrı bir isteği, örnek küçük.
- "Ya Böyle Olsaydı?" 12 Ara'dan beri en az 38 saatlik 11 videoda medyan 164 (982, 1.002, 908 ilk günlerde; son altısı 340, 5, 11, 11, 126, 82) ve 5 ölü videonun 3'ü bu seride;
  yayın planı 20 videonun 8'ini bu seriye veriyor. 20 Ara'da aynı seriden 1.110 ve 57 çıktı. (unverified, iki tepeli dağılım; seri mi slot mu ayrılamıyor: ölülerin ikisi 18:30'da.)
- Açılış A/B testi: satır henüz çıkmıyor (kol başına 48 saat+ 3 video yok). Ham: 19 Ara sakin 445, 190, 82 / hızlı 126, 26; 20 Ara hızlı 561, 73, 302 / sakin 1.110, 57.
  Render günlüklerinde ilk saniye hareketi hızlı kolda 2,7 / 2,6 / 5,0, sakin kolda 1,7 / 1,2.
- 20 Ara üretimi: Türkçe 5 üretildi, 5 yayınlandı (öz puan 6, 5, 6, 7, 7). Cloudflare 429 günün 2. videosunda (13:30 TR) geldi, sonraki videolarda görülmedi. Bütün çalışmalar başarılı, takılan iş yok.
- Rakip rekorları (20 Ara taraması, TR ilk 8): 3 hayvan (58-178 sn), 2 Türk tarihi (64-133 sn), 2 pratik "biliyor muydunuz" (20-28 sn), 1 "neden eğri" (45 sn). Bizim 20 Ara videoları: Satürn halkası, buzullar,
  altın, yıldırım, kedinin dili; hepsi 30-35 sn, tarih yok, 1 hayvan (302, 14 saatte). Durum aynı: seriyi yayın planı belirliyor, senarist listeyi yalnız konu araştırması için görüyor.
- İngilizce kanal: 2 abone (dün 0). 20 Ara'da 2 video yayınlandı: 18:01 "What if we caught one hour of sunlight?" 16 saatte 70, 20:01 "What if a wave stood taller than a skyscraper?" 14 saatte 280
  (kanalın şimdiye kadarki en iyisi). 19 Ara videoları 38-40 saatte 4 ve 56. Kuyrukta 4 video "approved" bekliyor (19 ve 20 Ara üretimi): yayın üretimin 2 gün gerisinden gidiyor.

## 22 Ara ölçümü: Türkçe videolar gerçek çekimsiz çıkıyor, İngilizce kanal kıpırdadı

`step=report` + `step=perf_table` (22 Ara 09:50 TR). Abone 59 (dün 57), 7 günde +12; 48 saatini dolduran 40 videoda 900'ü geçen 8, 1500'ü geçen yok, ölü 5, medyan 306.

| | video | medyan | 900+ | 100-700 | ölü (50 altı) | toplam izlenme |
|---|---|---|---|---|---|---|
| 12-16 Ara | 22 | 347 | 7 | 13 | 1 | 10.716 |
| 17-21 Ara (21 Ara videoları 14-21 saatlik) | 25 | 103 | 2 | 10 | 6 | 6.671 |

| gün | izlenmeler (yayın sırasıyla) |
|---|---|
| 19 Ara (62-69 saatlik) | 443, 126, 190, 26, 82 |
| 20 Ara (38-45 saatlik) | 743, 1.372, 78, 57, 307 |
| 21 Ara (14-21 saatlik) | 40, 52, 341, 103, 11 |

- **Gerçek çekim** (bu turda kurulan ölçüm; geçmiş için kaynak 12-21 Ara'nın 67 üretim günlüğü): Türkçe belgesel senaryosu 13 Ara'dan beri video başına ortalama 0-3 sahneye `stock` yazıyor
  (12 Ara 5,2; 13 Ara 3,4; 14 Ara 0,4; 15-16 Ara 2,0-2,4; 17 Ara 0,6; 18-20 Ara 1,6-2,6; 21 Ara 1,0), öz denetim bunların çoğunu "ilgisiz / uyumsuz" diye silip yapay zekâ görseline çeviriyor.
  21 Ara'nın 5 Türkçe videosunun 5'inde tek stok sahne vardı ve beşinde de silindi: videolar "sinematik belgesel (gerçek stok çekim)" diye üretilip gerçek çekimsiz çıktı
  (kalite günlüğü: 0-1 kesim, ortalama hareket 2,1-4,3). İngilizce videolar aynı günlerde 4-6 sahneye `stock` yazıyor (hikâye modu `belgesel.STORY` yalnız Türkçe: "stock yalnızca gerçekten uygun görüntü bulunabilirse").
  (unverified) İzlenmeyle ilişkisi bilinmiyor: 14-16 Ara videoları da az çekimliydi ve 900'ü geçenler oradaydı; günlükten yalnız istenen/çekilen sahne sayılabiliyor, render'da kalan sayı değil. Bu yüzden sayı artık üretim anında kaydediliyor.
- 17-21 Ara'da medyan 103 (12-16 Ara 347), ölü 6 (önce 1). 20 Ara'nın iki videosu (1.372 ve 743) son 6 günün en iyileri; 21 Ara yine zayıf. (unverified) Neden bilinmiyor.
- Açılış A/B testi (satır henüz çıkmıyor; ham, 14-69 saatlik): hızlı 126, 26, 743, 78, 307, 52, 103 (medyan 103) / sakin 443, 190, 82, 1.372, 57, 40, 341, 11 (medyan 136). Fark görünmüyor; kol başına ~10 doymuş video bekleniyor.
- 21 Ara üretimi: Türkçe 5 üretildi, 5 yayınlandı (öz puan 6, 7, 6, 6, 7); İngilizce 2 üretildi (6, 6), 2 yayınlandı. 13:30 TR çalışması "Belgesel senaryosu doğrulanamadı; genel yedek metin yayınlanmayacak" ile durdu
  (koruma çalıştı, sonraki çalışma videoyu üretti). 18:00 TR'de `review` Telegram bağlantı kopmasıyla (`notify.poll`, ConnectionResetError) düştü; sonraki çalışma temiz. Cloudflare 429 günün 6. videosunda (16:00 TR, İngilizce).
- Rakip rekorları (21 Ara taraması, TR ilk 8): 3 hayvan (58-178 sn), 2 Türk tarihi (64-133 sn), 2 pratik "biliyor muydun" (20-28 sn), 1 "neden eğri" (45 sn); liste 20 Ara ile aynı. Bizim 21 Ara videoları: Ay, Roma betonu,
  Dünya'nın çekirdeği, uzayda metal, kahve halkası; hepsi 31-33 sn, 1 tarih, hayvan yok. Durum aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 3 abone. 21 Ara 18:31 "What if you tried to sink in the Dead Sea?" 15 saatte 761 (kanalın en iyisi; aynı saatlerde Türkçe kanalın en iyisi 341), 20:01 "What if every city went dark tonight?" 14 saatte 223.
  20 Ara videoları 38-40 saatte 80 ve 293. Kuyrukta 4 video "approved" bekliyor (20 ve 21 Ara üretimi): yayın üretimin 2 gün gerisinden gidiyor.
- Günde 4 video denemesinin ilk günü 22 Ara; ölçülecek veri yok.

## 23 Ara ölçümü: Türkçe kanal geriliyor, Cloudflare 429'u geçici

`step=report` + `step=perf_table` (23 Ara 09:50 TR). Abone 60 (dün 59), 7 günde +12; 48 saatini dolduran 41 videoda 900'ü geçen 8, 1500'ü geçen yok, ölü 5, medyan 261.

| | video | medyan | 900+ | 100-700 | ölü (50 altı) | toplam izlenme | geçilmeyen (dağıtılanlar) |
|---|---|---|---|---|---|---|---|
| 13-19 Ara | 35 | 261 | 7 | 19 | 5 | 13.107 | %26,7 |
| 20-22 Ara (21 Ara 38-45, 22 Ara 14-21 saatlik) | 14 | 85 | 1 | 4 | 3 | 3.861 | %29,6 (yalnız 20 Ara) |

| gün | izlenmeler (yayın sırasıyla) | toplam |
|---|---|---|
| 20 Ara (62-69 saatlik) | 768, 1.392, 78, 56, 307 | 2.601 |
| 21 Ara (38-45 saatlik) | 40, 66, 360, 134, 11 | 611 |
| 22 Ara (14-21 saatlik, günde 4 videonun ilk günü) | 82, 31, 87, 449 | 649 |

- Günlük toplam izlenme 13-16 Ara'da 2.000-2.700 idi; 17, 19, 21 ve 22 Ara'da 600-900. Geçilmeyen oran düşmedi (%27 → %30): düşen YouTube'un ilk dağıtımı. (unverified) Neden bilinmiyor.
- 12 Ara'dan beri en az 38 saatlik videolarda seri medyanları: Uzayın Sırları 6 video 454; "Ya Böyle Olsaydı?" 15 video 164 (dördü 900+, beşi 60'ın altında); Bilim Şokları 7 video 136; Gündelik Bilim 5 video 71.
  Yayın planı 20 videonun 8'ini "Ya Böyle Olsaydı?" serisine veriyor. (unverified, iki tepeli dağılım, seri ile yayın saati ayrılamıyor.) Planı değiştirmek Serhat'ın kararı.
- **Cloudflare 429 geçici** (22 Ara günlükleri): 13:38 TR'ye kadar 33 görsel Cloudflare'den geldi; 14:03 TR'de "daily free allocation" 429'u geldi ve o videonun 19 görseli Pollinations'tan üretildi
  (iki fikir 5→4 ve 3→4 puan aldı, video 4/10 ile yayınlanmadı, yerine yenisi üretildi); 14:33 TR'deki çalışmadan itibaren aynı gün 42 görsel daha Cloudflare'den geldi (günde toplam 75; [[illustrasyonlar]] sayfasındaki "~60 görsel" hesabının üstü).
  15, 17, 18, 20, 21 Ara'da da aynı hata günde tek videoyu vurmuştu. Bu turda `imggen` kota hatasından 120 sn sonra Cloudflare'i yeniden yoklar hâle getirildi ([[illustrasyonlar]]).
- 22 Ara üretimi: Türkçe 5 üretildi (biri 4/10, bekliyor), 4 yayınlandı (öz puan 5, 6, 7, 5); İngilizce 2 üretildi (6, 6), 2 yayınlandı. Bütün çalışmalar başarılı. Kalite kapısı 5 Türkçe üretimin 4'ünde ilk fikri atıp yenisini istedi.
  Bir İngilizce üretimde Claude "max turns" hatası verdi, Gemini devraldı.
- Gerçek çekim (ilk gün, `gerçek` sütunu): yayınlanan Türkçe videolar 3/6, 1/6, 2/6, 5/6 sahne. En az 4 kuralı dörtte üçünde tutmadı: senarist sorguyu yazıyor ama Pexels'te uyan aday çıkmıyor
  ("stok video uygun değil, görsele dönülüyor": kamçı, sıcak tava, vakum göstergesi). 14-21 saatte en çok izlenen 5/6 olan (449); (unverified) tek gün, dört video.
- Açılış A/B testi (satır ilk kez çıktı, kol başına 5 video, 48 saat+): hızlı medyan 126, geçilmeyen %34,0 / sakin medyan 189, geçilmeyen %22,7. Geçilmeyen oranda 11 puan fark var ama izlenmeye yansımadı; kol başına ~10 video dolmadan karar yok.
- Rakip rekorları (22 Ara taraması, TR ilk 8): 3 hayvan (58-178 sn), 2 Türk tarihi (64-133 sn), 2 pratik "biliyor muydun" (20-28 sn), 1 "neden eğri" (45 sn); liste 20-21 Ara ile aynı. Bizim 22 Ara videoları: uzayda mum,
  tavada su damlası, vakumda marshmallow, tüylerin diken diken olması; hepsi 31-33 sn, tarih ve hayvan yok. Durum aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 5 abone (dün 3). 22 Ara 18:01 "What if Earth suddenly stopped spinning?" 16 saatte 877 (kanalın en iyisi; aynı saatlerde Türkçe kanalın en iyisi 449), 20:01 "What if you fell into freezing water?" 14 saatte 8.
  21 Ara videoları 38-39 saatte 758 ve 220. 48 saatini dolduran 8 videonun 4'ü ölü (üçü Fabrika'dan önceki eski videolar). Kuyrukta 4 video "approved" bekliyor: yayın üretimin 2 gün gerisinde, ikiz video ve ölçüm de 2 gün gecikiyor.
- Ölçülmeyen (bu turun sorusu): YPP'nin Shorts izlenme koşuluna uzaklık. `pace_line` yalnız aboneyi sayıyor. (unverified, elle) Türkçe kanal son 10 günde ~17.000 izlenme aldı, yani 90 günde ~150.000;
  koşulun güncel sayıları bu turda doğrulanmadı. Ölçüm kurulmadı.

## 24 Ara ölçümü: senaryoyu yazan model sessizce değişiyordu

`step=diag` + `step=report` + `step=perf_table` (24 Ara 09:50 TR). Abone 60 (dün 60), 7 günde +11; 48 saatini dolduran 42 videoda 900'ü geçen 8, 1500'ü geçen yok, ölü 7, medyan 262.

| | video | medyan | 900+ | 100-700 | ölü (50 altı) | toplam izlenme | geçilmeyen (dağıtılanlar) |
|---|---|---|---|---|---|---|---|
| 14-20 Ara | 35 | 262 | 6 | 17 | 5 | 12.969 | %27,7 |
| 21-23 Ara (22 Ara 38-45, 23 Ara 14-21 saatlik) | 13 | 87 | 0 | 4 | 5 | 2.676 | %25,5 (yalnız 21 Ara) |

| gün | izlenmeler (yayın sırasıyla) | toplam | gerçek çekim |
|---|---|---|---|
| 21 Ara (62-69 saatlik) | 40, 66, 364, 141, 11 | 622 | ölçüm yok |
| 22 Ara (38-45 saatlik) | 87, 39, 92, 583 | 801 | 3/6, 1/6, 2/6, 5/6 |
| 23 Ara (14-21 saatlik) | 44, 823, 19, 367 | 1.253 | 2/6, 5/6, 2/6, 7/7 |

- **Claude tur sınırı** (bu turun bulgusu): `ideas._claude_cli` düz istekleri `--max-turns 1` ile çağırıyor. Claude önce bir araç denerse tek tur biter, CLI "Reached max turns (1)" verir ve istek
  `llm_gemini`'ye, orada da zincirin son halkası `gemini-flash-lite-latest`'e düşer. Üretim günlüklerinde: 17-21 Ara 36 üretimde 0, 22 Ara 1, 23 Ara 7 üretimin 3'ü (CLI 2.1.351-353 → 2.1.355 → 2.1.357; iş akışı her çalışmada en yeni CLI'yi kurar).
  23 Ara'da iki Türkçe videonun senaryosunu (10:00 ve 11:00 UTC) ve bir İngilizce videonun öz denetimini flash-lite yaptı: 11:00'deki video soru kalıbı dışında "Antik Mısır'ın Kayıp Sırrı" başlığıyla çıktı (16 saatte 19 izlenme;
  (unverified) 18:00 slotu zaten zayıf, neden ayrılamaz), İngilizce video görsellere 9/10 aldı (Claude'un o günkü puanları 3-7) ve kalite kontrolünde kanca metni 9 kelime diye başarısız oldu.
  Bu turda tur sınırına takılan çağrı üç kat turla (1 → 3, görselli 4 → 12, web 20 → 60) bir kez daha Claude'a soruluyor, o da olmazsa Gemini (`ideas._turns`, `tests/test_claude_tur.py`).
  Yerelde doğrulandı (CLI 2.1.358): araç gerektiren istek 1 turda aynı hatayı veriyor, 3 turda cevap dönüyor. Ölçüt: günlüklerde "Claude tur sınırına takıldı" satırından sonra "Gemini deneniyor" gelmemeli.
- **Gerçek çekim** (22-23 Ara, 8 video, 14-45 saatlik): 5 ve üstü gerçek çekimli üç video 583, 823, 367; 3 ve altı beş video 87, 39, 92, 44, 19. (unverified, iki gün, sekiz video; üçünden ikisi 15:30 ve 20:00 slotunda.)
  En az 4 kuralı 8 videonun 5'inde tutmadı: Pexels'te uyan aday yok ("stok video uygun değil": kibrit kutusu, spagetti kırma, kil mühür, ıslak kumda tek ayak izi).
- 18:00 slotu günde 4 video düzeninde de zayıf: 22 Ara 92, 23 Ara 19. 48 saat+ 9 videoda medyan 56, 4 ölü; öteki slotların medyanı 262-443.
- Açılış A/B testi (48 saat+): hızlı 7 video, medyan 126, geçilmeyen %30,8 / sakin 8 video, medyan 189, geçilmeyen %23,7. Yön dünküyle aynı (geçilmeyen oran hızlıda yüksek, izlenme değil); kol başına ~10 video bekleniyor.
- 23 Ara üretimi: Türkçe 5 üretildi (spagetti videosu 4/10, bekliyor), 4 yayınlandı; dördünün de öz puanı 5 (önceki günler 5-7). İngilizce 2 üretildi (9 ve 6), 2 yayınlandı. Bütün çalışmalar başarılı.
  Cloudflare 429 günün 2. videosunda (13:30 TR) geldi; o videoda yalnız 2 görsel Pollinations'tan üretildi (5/6 gerçek çekim), video 5/10 ile yayınlandı ve günün en çok izleneni oldu (823).
  Kalite kapısı 5 Türkçe üretimin 2'sinde ilk fikri atıp yenisini istedi.
- Rakip rekorları (23 Ara taraması, TR ilk 8): 3 hayvan (58-178 sn), 2 Türk tarihi (64-133 sn), 2 pratik "biliyor muydun" (20-28 sn), 1 "neden eğri" (45 sn); 5'i 58 saniye ve üstü. Bizim 23 Ara videoları: ıslak kum,
  deniz tuzu, Tutankamon mezarı, havadaki toz; hepsi 29-33 sn, 1 tarih (Mısır), hayvan yok. Durum aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 6 abone (dün 5). 23 Ara 18:01 "What if you sliced a giant tree in half?" 16 saatte 295, 20:01 "What if Earth lost its magnetic field?" 14 saatte 103. 22 Ara videoları 38-40 saatte 890 ve 9;
  21 Ara videolarında geçilmeyen %45,5 (758 izlenme) ve %33,0 (220). Kuyrukta 4 video "approved" bekliyor (22 ve 23 Ara üretimi): yayın üretimin 2 gün gerisinde.
- Ölçülmeyen (bu turun sorusu): senaryoyu, öz denetimi ve stok seçimini hangi modelin yaptığı kuyruk kaydına yazılmıyor; yalnız günlükten okunabiliyor (günlükler 90 gün sonra silinir). Ölçüm kurulmadı (bir turda tek geliştirme).

## 25 Ara ölçümü: Türkçe kanal geriliyor, İngilizce kanal video başına öne geçti, YPP'ye uzaklık ilk kez ölçüldü

`step=diag` + `step=report` + `step=perf_table` (25 Ara 09:50 TR). Abone 60 (dün 60), 7 günde +9; 48 saatini dolduran 42 videoda 900'ü geçen 6, 1500'ü geçen yok, ölü 8, medyan 189.

| | video | medyan | 900+ | ölü (50 altı) | toplam izlenme | geçilmeyen (dağıtılanlar) |
|---|---|---|---|---|---|---|
| 15-21 Ara | 35 | 196 | 5 | 6 | 11.604 | %28,2 |
| 22-24 Ara (23 Ara 38-44, 24 Ara 14-20 saatlik) | 12 | 77 | 0 | 3 | 2.581 | %20,6 (yalnız 22 Ara, 3 video) |

| gün | izlenmeler (yayın sırasıyla) | toplam | gerçek çekim |
|---|---|---|---|
| 22 Ara (62-69 saatlik) | 87, 39, 95, 609 | 830 | 3/6, 1/6, 2/6, 5/6 |
| 23 Ara (38-44 saatlik) | 55, 823, 43, 560 | 1.481 | 2/6, 5/6, 2/6, 7/7 |
| 24 Ara (14-20 saatlik) | 129, 11, 66, 64 | 270 | 4/7, 4/7, 4/7, 2/6 |

- **YPP'ye uzaklık** (bu turda kurulan ölçüm): Türkçe kanal son 90 günde 28.184 nitelikli izlenme (10 milyonun %0,28'i; ara basamağın %0,94'ü), 60 abone. İngilizce kanal 963 nitelikli izlenme, 7 abone.
  Reklam geliri eşiği günde ~111.000 nitelikli izlenme ister; kanalın en iyi günleri (13-16 Ara) günde 2.000-2.700 ham izlenmeydi. Bugünkü biçim ve hızla Shorts reklam geliri ulaşılabilir uzaklıkta değil; karar Serhat'ın.
- **İngilizce kanal video başına öne geçti**: 22-24 Ara'nın 6 İngilizce videosu 1.011, 9, 303, 110, 356, 245 (medyan 274); aynı günlerin 12 Türkçe videosunda medyan 77, 900'ü geçen yok. İngilizce kanal 7, Türkçe kanal 60 abone.
  (unverified, küçük örnek; İngilizce kanal günde 2, Türkçe 4 video yüklüyor.)
- **Gerçek çekim** (22-24 Ara, 12 video): 4 ve üstü gerçek çekimli altı video 11, 66, 129, 560, 609, 823; 4'ün altındaki altı video 39, 43, 55, 64, 87, 95. 500'ü geçen üç videonun üçü de 5+ çekimli; ama 24 Ara'nın 4/7 çekimli üç videosu 14-20 saatte 11-129. (unverified, küçük örnek.)
- **18:00 slotu**: 48 saat+ 9 videoda medyan 56, 4 ölü, geçilmeyen %16,7; öteki slotların medyanı 262-364. 22, 23, 24 Ara'nın 18:00 videoları 95, 43, 66. Slot saatleri Serhat'ın kararı.
- **Açılış A/B testi** (48 saat+): hızlı 9 video, medyan 126, 900+ yok, 1 ölü, geçilmeyen %29,1 / sakin 10 video, medyan 95, 1 tanesi 900+, 3 ölü, geçilmeyen %22,0. Kol başına ~10 video doldu: geçilmeyen oran hızlı kolda 7 puan yüksek
  (23 ve 24 Ara'da da aynı yön), izlenme farkı yok. Karar ("hepsi hızlı" ya da teste devam) Serhat'a soruldu; 25 Ara'da taban iki kolda da değişti ([[sinema-belgesel]]).
- **Kalite kapısı bir gün boyunca yanlış hedefle çalıştı**: 24 Ara'nın 5 Türkçe üretiminin 4'ünde ilk fikir "5/10 < hedef 8/10" diye atıldı (puanlar 5, 5, 4, 6). Hedef `meta["scores"]`'un son 5 kaydının en iyisinin 1 altı (`main.generate`) ve bu liste
  kanallar arasında ortak: 23 Ara'da flash-lite'ın İngilizce videoya verdiği 9/10 listedeydi. Her atılan fikir yeni senaryo, stok araması ve görsel demek; günün 3. üretiminde Cloudflare 429 geldi, video 3-4 puan alıp yayınlanmadı ("Ateşteki odun neden çıtırdar?", bekliyor).
  (unverified) 429'un atılan fikirlerden kaynaklandığı ölçülmedi. Düzeltilmedi (bir turda tek geliştirme): hedef kanal başına hesaplanmalı ya da tek bir aykırı puan onu belirlememeli.
- 24 Ara üretimi: Türkçe 5 üretildi, 4 yayınlandı (öz puan 5, 6, 5, 5); İngilizce 2 üretildi (6, 5), 2 yayınlandı (18:01 "What if ocean salt covered all the land?" 16 saatte 356, 20:01 "What if a cloud fell on you?" 14 saatte 245).
  Gündüz üretim günlüklerinde "LLM: Claude olmadı" satırı yok. İki Türkçe videoda render sonrası kalite kontrolü "kanca metni 3 kelime (hedef 4-8)" diye BAŞARISIZ dedi; kontrol uyarı kipinde (`video.quality_gate: warn`), "Ağaçkakan neden sersemlemiyor?" yayınlandı.
- 24 Ara akşamı (22:52-02:11 TR) 10 `preview` denemesi çalıştı: biri Telegram'a video yüklerken zaman aşımıyla düştü, biri iptal edildi, Cloudflare görsel kotası bitikti (günlüğüne bakılan 8 denemenin 8'inde 429), 00:40 TR denemesinde senaryo
  bir kez flash-lite'a düştü (3 turla da "Reached max turns"; #124 00:53 TR'de araçları kapattı, sonraki denemelerde görülmedi). Yeni yöntemin (nesil `25ara`) ilk üretim günü 25 Ara; ölçülecek veri yok.
- Rakip rekorları (24 Ara taraması, TR ilk 8): 5 pratik "ilginç bilgi" (28-76 sn: "Arabayla takla atarsan kemeri hemen çözme", "Köprüye neden 1000 delik açtı?"), 2 Türk tarihi (64 ve 133 sn), 1 vahşi doğa (58 sn); 6'sı 52 saniye ve üstü.
  Bizim 24 Ara videoları: çatıdaki uzay taşı, Güneş yok olsa, yapraklar, ağaçkakan; hepsi 31-33 sn, tarih yok. Global ilk 8: 3 dünya rekoru / spor, 2 savaş tarihi, 1 vücut ("What happens to a pimple you don't pop?", 27 sn), 1 deney; bizim İngilizce videoların hepsi "What if".
  Durum aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 7 abone (dün 6). Kuyrukta 4 video "approved" bekliyor (23 ve 24 Ara üretimi); Türkçe kanalda 2 düşük puanlı video (4/10; 23 ve 24 Ara) onay bekliyor, 3 gün dolunca silinir.

> ⚠️ `meta["scores"]` kanallar arasında ortak: kalite kapısının hedefi (`main.generate`, `quality_bar`) öteki kanalın tek bir yüksek puanıyla yükselir ve o puan son 5 kayıttan çıkana kadar
> Türkçe kanalın her ilk fikri atılır (24 Ara: 5 üretimin 4'ü). Günlükte "kalite kapısı: N/10 < hedef M/10" satırında M, kanalın kendi son puanlarından 2+ yüksekse neden budur.

> ⚠️ `claude -p --max-turns 1` yalnız Claude hiç araç kullanmazsa cevap verir. CLI sürümü iş akışında sabit değil (`npm install -g @anthropic-ai/claude-code`, her çalışmada en yeni): bir sürümde Claude araç denemeye başlarsa
> hata "Reached max turns" olur ve istek sessizce Gemini'ye düşer, çalışma yine "success" biter. `ideas._claude_cli` içindeki yeniden denemeyi (`TURN_LIMIT`, `_turns`) kaldırma; günlükte "LLM: Claude olmadı" satırlarını her tur say.

## 26 Ara ölçümü: yeni yöntemin ilk günü iyi başladı, ikiz video aynı konuyu aynı kanala ikinci kez çıkardı

`step=diag` + `step=report` + `step=perf_table` (26 Ara 09:50 TR). Abone 62 (dün 60), 7 günde +10; 48 saatini dolduran 42 videoda 900'ü geçen 6, 1500'ü geçen yok, ölü 8, medyan 189.

| gün | izlenmeler (yayın sırasıyla) | toplam | gerçek çekim |
|---|---|---|---|
| 23 Ara (62-68 saatlik) | 58, 991, 48, 602 | 1.699 | 2/6, 5/6, 2/6, 7/7 |
| 24 Ara (38-44 saatlik) | 190, 24, 91, 199 | 504 | 4/7, 4/7, 4/7, 2/6 |
| 25 Ara (14-20 saatlik; yöntem `25ara`) | 1.506, 32, 335, 422 | 2.295 | 4/7, 3/7, 3/7, 4/7 |

- **Yeni yöntemin ilk günü** (25 Ara): dört video 14-20 saatte 2.295 izlenme; aynı yaşta 24 Ara 270, 23 Ara 1.253 idi. "Venedik'in altındaki odun neden çürümüyor?" 20 saatte 1.506: 14 Ara'dan beri 1.500'ü geçen ilk video
  (Tarihin Gizemleri, hızlı açılış, 4/7 gerçek çekim, 30 sn). (unverified) Tek gün, dört video; `🆕 Yöntem 25ara` satırı her grupta 3 video 48 saatini doldurunca (~28 Ara) çıkacak.
  Aynı günün 15:30 videosu "Deniz aniden çekilseydi ne yapardın?" 18 saatte 32: kalite kontrolü "kanca metni 3 kelime" diye BAŞARISIZ demişti (uyarı kipi), düzeltme turu puanı 6 → 5 düşürdüğü için ilk sürüm yayınlandı.
- **Son 3 gün / önceki hafta** (Türkçe): 23-25 Ara 12 video, medyan 195, 900+ 2, ölü 3 (toplam 4.498; 25 Ara henüz 14-20 saatlik) / 16-22 Ara 34 video, medyan 153, 900+ 3, ölü 7 (toplam 9.802).
  48 saatini dolduranlarda ölü oranı arttı: 21-23 Ara 13 videonun 4'ü (%31), 14-20 Ara 29 videonun 4'ü (%14). Ölüler: 21 Ara 40 ve 11, 22 Ara 39 (1/6 gerçek çekim), 23 Ara 48 (2/6).
- **Gerçek çekim satırı ilk kez doldu** (48 saat+, 8 video): 1-2 sahne 4 video, medyan 58, 2 ölü / 3+ sahne 4 video, medyan 609, 1 tanesi 900+, ölü yok; geçilmeyen oran aynı (%25,5 / %24,7). (unverified, 8 video.)
- **Açılış A/B testi** (48 saat+): hızlı 10 video, medyan 141, 1 tanesi 900+, 1 ölü, geçilmeyen %28,9 / sakin 13 video, medyan 80, 1 tanesi 900+, 4 ölü, geçilmeyen %23,9. Yön dünküyle aynı; karar Serhat'ta.
- **İkiz video aynı konuyu ikinci kez yayınladı** (bu turun bulgusu ve düzeltmesi): İngilizce kanal 24 Ara 18:01'de kendi yazdığı "What if ocean salt covered all the land?" videosunu yayınladı (40 saatte 360).
  25 Ara'da ikiz sırası Türkçe kanalın "Denizin tuzu karaya serilseydi ne olurdu?" videosunu (991) seçti ve 20:01'de "What if all the ocean's salt were spread over land?" diye aynı kanala çıkardı: 14 saatte 1 izlenme.
  `ikiz.sec` yalnız izlenmeye bakıyordu, alan kanalın o konuyu yapıp yapmadığına değil. İngilizce kanal günde 2 video yüklüyor; bir slot boşa gitti. Düzeltme ve tuzak [[ikiz-video]].
  Aynı risk ters yönde de vardı: İngilizce "What if raindrops never slowed down?" (25 Ara, 16 saatte 125) Türkçe kanalın 19 Ara videosuyla ("Ya yağmur damlası hiç yavaşlamasaydı?") aynı konu.
- 25 Ara üretimi: Türkçe 5 üretildi, 4 yayınlandı (öz puan 6, 6, 6, 6; yayın 13:41, 15:31, 18:01, 20:01). Günün ilk üretimi "İnsanlar yok olsa metroya ne olur?" (yarış puanı 88) Cloudflare 429 yüzünden
  Pollinations görselleriyle 4/10 aldı, onay bekliyor; 429 yalnız o çalışmada (13:00 TR) görüldü, sonraki altı üretimde yok. İngilizce 2 üretildi, 2 yayınlandı (6 ve ikiz 5). Bütün çalışmalar başarılı,
  "LLM: Claude olmadı" ve "kalite kapısı: N/10 < hedef" satırı yok, yedek senaryo yok.
- Kuyruk: Türkçe kanalda 2 düşük puanlı video onay bekliyor ("Ateşteki odun neden çıtırdar?" 24 Ara, "İnsanlar yok olsa metroya ne olur?" 25 Ara; 3 gün dolunca silinir).
  İngilizce kanalda eski yöntemle üretilmiş 2 video ("What if a forest burned to ash?", "What if your skin turned clear?"; 24 Ara) yedek olarak "approved" bekliyor.
- Rakip rekorları (25 Ara taraması, TR ilk 8): 4 pratik "ilginç bilgi" (28-76 sn), 2 hayvan (58 ve 178 sn), 2 Türk tarihi (64 ve 133 sn); 6'sı 52 saniye ve üstü. Bizim 25 Ara videoları: Venedik'in kazıkları, denizin çekilmesi,
  Ay'daki ayak izi, buz küpü; hepsi 27-30 sn. Günün en iyisi tarih videosuydu (Venedik). Global ilk 8: 2 vücut ("What happens to a pimple/boil you don't pop?", 27-29 sn), 3 dünya rekoru / spor, 1 hayvan, 1 savaş tarihi, 1 deney;
  bizim İngilizce videoların ikisi de "What if". Durum aynı: seriyi yayın planı belirliyor.
- İngilizce kanal: 7 abone (dün 7). 48 saat+ 14 videoda medyan 80, 5 ölü; 18:00 slotu medyan 313 (5 video), 20:00 slotu medyan 114 (6 video). Son 90 günde 1.178 nitelikli izlenme.
- YPP: Türkçe kanal son 90 günde 28.558 nitelikli izlenme (10 milyonun %0,29'u), 62 abone; 500 aboneye bu hızla ~307 gün.
- (unverified) Türkçe kanala henüz hiç ikiz girmedi: 25 Ara'nın iki ikiz sırasında da "promptlab_en kanalında 189 izlenmeyi geçen yeni video yok" yazdı. İngilizce kanalda 22 Ara'dan sonra üretilip 189'u geçen
  video var mı, tarifi depoda mı, buradan görülemiyor (`meta["ikiz"]` şifreli depoda); bir sonraki tur `sec` için bir döküm satırı gerekebilir.
- Ölçülmeyen (bu turun sorusu): ikiz videonun kaynağına göre nasıl gittiği raporda ayrı satır değil (yalnız `kalıp = ikiz` sütunu); bugün tek ikiz var, ölçüm kurulmadı (bir turda tek geliştirme).

## 27 Ara ölçümü: kanal rekoru (2.507), açılış testi sonuçlandı

`step=diag` + `step=report` + `step=perf_table` (27 Ara 09:55 TR). Abone 62 (dün 62), 7 günde +7; 48 saatini dolduran 42 videoda 900'ü geçen 4, 1500'ü geçen yok, ölü 9, medyan 164.

| gün | izlenmeler (yayın sırasıyla) | toplam | gerçek çekim | açılış |
|---|---|---|---|---|
| 24 Ara (62-68 saatlik) | 226, 35, 109, 268 | 638 | 4/7, 4/7, 4/7, 2/6 | hızlı, sakin, sakin, hızlı |
| 25 Ara (38-44 saatlik; yöntem `25ara`) | 2.507, 42, 897, 720 | 4.166 | 4/7, 3/7, 3/7, 4/7 | hızlı, sakin, hızlı, sakin |
| 26 Ara (14-21 saatlik) | 173, 23, 859, 53 | 1.108 | 4/6, 3/7, 5/7, 4/7 | hızlı, sakin, hızlı, sakin |

- **Kanal rekoru**: "Venedik'in altındaki odun neden çürümüyor?" 44 saatte 2.507 (önceki en iyi 1.707; Tarihin Gizemleri, hızlı açılış). 25 Ara'nın dört videosu 4.166 izlenme: 13-16 Ara'nın günlük 2.000-2.700'ünün üstünde.
- **Son 3 gün / önceki hafta** (Türkçe): 24-26 Ara 12 video, medyan 200, 900+ 1, ölü 3, toplam 5.912 / 17-23 Ara 33 video, medyan 95, 900+ 3, ölü 8, toplam 9.326. Ölü oranı aynı (%25 / %24): yeni yöntem iyi videoyu büyüttü, ölüyü azaltmadı.
  25-26 Ara'nın iki ölüsü de 15:30 videosu ve ikisi de sakin açılışlı (42, 23).
- **Açılış testi sonuçlandı** (bu turun bulgusu ve değişikliği): 22-26 Ara'da hızlı 9 video medyan 609, ölü yok / sakin 11 video medyan 53, 5 ölü. "Zayıf slot" diye izlenen 15:30 ve 18:00'in zayıf videoları sakin kolun videolarıydı
  (kol sırayla dağıtıldığı ve günde 4 video üretildiği için 15:30 beş günün dördünde sakine düştü). Türkçe kanal artık hep hızlı açılıyor; sayılar, tuzak ve geri alma [[sinema-belgesel]].
- **Yayın saati satırı bu yüzden yeniden okunmalı**: 18:00 slotunun 48 saat+ medyanı 56 (9 video, 4 ölü), ama 25 ve 26 Ara'nın hızlı açılışlı 18:00 videoları 897 ve 859. (unverified) Slot etkisi ile açılış etkisi 22-26 Ara verisinde iç içe.
- **Gerçek çekim** (48 saat+): 1-2 sahne 5 video, medyan 59, 2 ölü / 3+ sahne 7 video, medyan 226, 1 tanesi 900+, 1 ölü.
- 26 Ara üretimi: Türkçe 4 üretildi, 4 yayınlandı (öz puan 6, 5, 6, 6; yayın 13:13, 15:31, 18:01, 20:01); İngilizce 2 üretildi, 2 yayınlandı (5 ve ikiz 6). Bütün çalışmalar başarılı; Cloudflare 429, "LLM: Claude olmadı",
  "kalite kapısı: N/10 < hedef" ve yedek senaryo yok. "Ya Akdeniz tamamen kurusaydı?" kalite kontrolünde yine "kanca metni 3 kelime (hedef 4-8)" diye BAŞARISIZ aldı (uyarı kipi, yayınlandı; 21 saatte 173).
  Başlık açılış sorusuna çevrildiği için (`ideas.soru_baslik`) kısa "Ya ... -saydı?" soruları bu kuralı hep çiğner; (unverified) izlenmeye etkisi ölçülmedi, kural ya da yarış değiştirilmedi.
- Kuyruk: Türkçe kanalda 1 düşük puanlı video onay bekliyor ("İnsanlar yok olsa metroya ne olur?", 25 Ara; 3 gün dolunca silinir); 26 Ara gecesi 1 eski bekleyen video silindi. İngilizce kanalda 1 eski yöntem videosu yedekte ("What if your skin turned clear?").
- Rakip rekorları (26 Ara taraması, TR ilk 8): 2 hayvan (58 ve 178 sn), 4 pratik "ilginç bilgi" (28-76 sn), 2 Türk tarihi (64 ve 133 sn); 6'sı 52 saniye ve üstü. Bizim 26 Ara videoları: kuruyan Akdeniz, çatlak cam, Güneş tutulması,
  yeşil Sahra; hepsi 29-35 sn, tarih ve hayvan yok. Global ilk 8: 2 vücut (27-29 sn), 3 dünya rekoru / spor, 1 hayvan, 1 savaş tarihi, 1 deney; bizim İngilizce videolar "What if Niagara..." ve ikiz. Durum aynı: seriyi yayın planı belirliyor;
  kanalın rekoru ise bir tarih videosu (plan 20 videonun 2'sini tarihe veriyor; planı değiştirmek Serhat'ın kararı).
- İngilizce kanal: 7 abone (dün 7). 26 Ara 18:01 "What if Niagara Falls suddenly ran dry?" 16 saatte 529, 20:01 ikiz "Why doesn't the wood under Venice rot?" 14 saatte 66. İki ikizin ikisi de 20:00'de çıktı (1 ve 66);
  kendi yazdığı videolar aynı günlerde 18:00'de 167 ve 529. (unverified, 2 ikiz; 20:00 slotu İngilizce kanalda zaten zayıf: medyan 114, 18:00 361.) 48 saat+ 16 videoda medyan 114, 5 ölü. Son 90 günde 1.440 nitelikli izlenme.
- YPP: Türkçe kanal son 90 günde 28.721 nitelikli izlenme (10 milyonun %0,29'u), 62 abone; 500 aboneye bu hızla ~438 gün (7 günde +7).
- Ölçülmeyen (bu turun sorusu): izlenmenin aboneye dönüşümü. 22-26 Ara'da ~8.400 izlenmeye karşı 7 günde +7 abone (kabaca binde 1); hangi videonun abone getirdiği raporda yok (`collect` kazanılan aboneyi topluyor ama
  `perf_table` yazmıyor). Ölçüm kurulmadı (bir turda tek geliştirme).

> ⚠️ Açılış kolu sırayla dağıtılırken günlük video sayısı çiftse kol yayın saatine yapışır (22-26 Ara: 13:00 beş günün dördünde hızlı, 15:30 beş günün dördünde sakin). Sırayla dağıtılan yeni bir A/B kurarken kolu günün sırasına değil
> rastgele ya da güne göre kaydırarak ver; yoksa "slot zayıf" ile "kol zayıf" ayrılamaz.

> ⚠️ Müdür turunun çalıştığı bulut ortamında `google-auth` / `google-api-python-client` kurulu olmayabilir (27 Ara: ağ kapalı, pip yok); `fabrika.main`'i içe aktaran 10 test dosyası toplanamaz.
> O gün testler, bu kitaplıkların yalnız içe aktarma adlarını taşıyan geçici bir taklit klasörü `PYTHONPATH`'e eklenerek çalıştırıldı (369 geçti). Depoda test iş akışı yok.

## 21 Ara kararı: bir hafta günde 4 video

Serhat onayladı (21 Ara 23:25 TR). Türkçe kanal 22 Ara'dan itibaren günde 4 video, slotlar 13:00 / 15:30 / 18:00 / 20:00 (`channels.yaml`; önce 5 video, 12:30-20:00).
Dayanak: 12-20 Ara'da 50 izlenmenin altında kalan videoların hepsi, sonraki yükleme 1,5 saat (12 Ara'da 30 dk) içinde gelen videolardı; en az 2 saat tek kalan
16:30 ve 20:00 videolarında ölü yok. 48 saat+ medyanlar: 13:00 221, 14:30 416, 16:30 250, 18:30 155 (3 ölü), 20:00 484. (unverified) Neden-sonuç değil: saat ile
"sonraki yüklemeye yakınlık" ayrılamıyor. Ölçüt (~29 Ara): ölü video oranı, video başına medyan ve günlük toplam izlenme, 12-16 Ara ile karşılaştırılarak.
> ⚠️ 22 Ara'da Türkçe videolar ayrıca en az 4 gerçek çekim planına geçti ([[sinema-belgesel]]). 22 Ara'dan sonraki videolarda iki değişiklik birlikte:
> 29 Ara karşılaştırması video sayısının ve gerçek çekimin etkisini ayıramaz. Ayrım için `🎥 Gerçek çekim` satırı ve yayın saati satırı ayrı okunmalı.

## Bilinen açıklar (15 Ara)

- (18 Ara'da düzeltildi) `main._due` günlük kotayı ham sayıyla hesaplıyordu, düşük puanlı videonun yerine yenisi üretilmiyordu; ayrıntı [[calisma-akisi]].
- 14 Ara'da günün ilk videosundan itibaren Cloudflare görsel üretimi 429 verdi ("daily free allocation of 10,000 neurons"); bütün yapay zekâ görselleri
  Pollinations'tan geldi, öz puanlar 4-7'ye düştü, 5 Türkçe videonun 3'ünde kalite kapısı yeni fikir istedi. 12-13 Ara günlüklerinde bu hata yok. Neden bilinmiyor.
- `diag` test mesajı `TG_CHAT_ID` secret'ı boş olduğu için hep "chat_id is empty" der; gerçek bildirimler `notify.chat()` ile depodaki sohbete gider (yanlış alarm).

## Yazara verilen izleyici verisi (24 Ara)

`analytics.learn_block(meta, kanal, ana)`: `prompt_block` (3 iyi / 3 kötü) + `acilis_ligi` (izlenip geçilmeyen orana göre 8 tutan / 8 kaydırılan açılış).
Yazar buna bakarak 8 aday açılış yazar ve birinciyi videoya çevirir (`ideas._yaris`, logda "açılış yarışı:"). 65 ve üstü alan kaybeden adaylar `meta["havuz"]`'da birikir (kanal başına 15), sonraki yarışa en çok 3'ü girer.
Ölçü: 35 dağıtılan Türkçe videoda izlenme ile kaydırılmama oranı Spearman +0,41; ortalama izlenme yüzdesi -0,03 (küçük örnek).

> ⚠️ İngilizce kanala 24 Ara'ya kadar hiç izleyici verisi verilmiyordu (`PERF` yalnız ana kanalda doluydu). Artık `meta["perf_other"]`'dan
> kendi verisini görür; ligi 10 videoya ulaşana kadar Türkçe kanalın ligi "kardeş kanal" olarak eklenir.

## Yöntem kıyası: 25 Ara öncesi ve sonrası

24-25 Ara gecesi üretim yöntemi birlikte değişti: 8 adaylı açılış yarışı, ilk karede sorunun sonucu, sessiz bekleme kesildi, bulunan gerçek
çekim korunuyor (en az 4), yatay 4K stok, parlak renk, tek düzeltme turu. Kuyruk kaydı `nesil` ve `hook_real` taşır; `analytics.nesil_groups`
raporda ve `perf_table`'da (`🆕 Yöntem 25ara`) önceki ve yeni videoları ayrı gösterir. İlk anlamlı sonuç ~29-30 Ara (her grupta en az 3 video, 48 saat+).

> ⚠️ Değişiklikler birlikte yapıldı: kıyas "paket işe yaradı mı" sorusunu yanıtlar, hangisinin yaradığını değil. Tek ayrım açılış karesi
> (gerçek çekim ya da yapay görsel) ve süren hızlı/sakin açılış testi.
