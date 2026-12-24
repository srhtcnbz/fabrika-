---
title: İkiz video: aynı video iki dilde
type: subsystem
created: 2026-12-22
updated: 2026-12-25
sources:
  - code: fabrika/ikiz.py
  - code: fabrika/main.py
  - code: fabrika/video.py
  - code: fabrika/belgesel.py
  - code: channels.yaml
  - code: tests/test_ikiz.py
verified_at: 8fe7026
---

# İkiz video

Serhat (22 Ara): "neden kanallardaki videolar farklı, aynı videoları kullansak ya?" ve ardından "hangisi iyi gidiyorsa diğerini ona
uydur, fifty fifty de olabilir". İki kanal ([[kanal-yapisi]]) birbirinin iyi giden videosunu aynı sahneler ve aynı stok çekimlerle,
kendi dilinde yayınlar. Kaynak kanal `channels.yaml` içindeki `ikiz: <kanal>` alanıdır.

1. Her kanal kendi yazdığı videonun tarifini saklar: `ikiz.tarif` seslendirmeden önceki son senaryoyu alır, stok sorgusunu seçilmiş
   çekimin kimliğiyle (`pexels:<id>` / `pixabay:<id>`) değiştirir; `ikiz.sakla` `meta["ikiz"]` deposuna koyar (kanal başına 60, 21 gün).
   İkizin ikizi yapılmaz; düşük puanlı, haber, fragman ve tarihe bağlı (Gökyüzü Takvimi) videolar saklanmaz.
2. Yarı yarıya: günün 2. ve 4. üretimi ikiz sırasıdır (`ikiz.sirasi`). `ikiz.sec` kaynak kanalda 12 saatini doldurmuş (`MIN_YAS_S`; 24 Ara'ya kadar 24) ve ALAN kanalın
   medyanını (son 10 gün, 48 saat+; en az 100) geçmiş videolardan en çok izleneni seçer. Yoksa sıra kanalın kendi videosuna kalır.
   Böylece iyi giden kanal kendiliğinden ötekini besler.
3. `ikiz.cevir` yalnız metin alanlarını çevirir; çekim, süre ve hareket koddan kopyalanır. Çeviri bozuksa, uygun video yoksa ya da LLM cevap
   vermezse kanal kendi videosunu üretir. Tek kültüre özgü içeriği çevirmen `skip` ile atlatır.
4. İkizde öz denetim çalışmaz (kaynağı denetlendi); puan kaynaktan gelir. `perf_table`'da kalıp sütunu `ikiz` yazar.

> ⚠️ Yayınlanan videonun `spec`'i kuyruktan silinir ve videonun kendisi depodan kalkar: 22 Ara öncesi videoların tarifi yok, ikizlenemez.

> ⚠️ Tarif seslendirmeden ÖNCE alınmalı: `tts.synth` süreleri uzatır, `shots.split_long` sahneleri ikiye böler; sonrasında alınan tarif
> ikinci kez bölünür.

> ⚠️ Kare yolları (`frames`, `src`) başka çalışmada yoktur; saklanırsa sahne siyah kalır. `ikiz.GECICI` listesi bunları atar.

> ⚠️ `belgesel.prepare_visuals` geçmiş sahnelerinde (`gecmis`) stok sorgusunu siler; kimliği sabitlenmiş çekim (`pexels:` / `pixabay:`) hariç.
> Bu istisna kalkarsa ikizin geçmiş sahneleri kaynaktan farklı çıkar.

> ⚠️ 29 Aralık'taki Türkçe kanal ölçümünde (günde 4 video, en az 4 gerçek çekim) kalıbı `ikiz` olan videoları ayrı say: 24 Aralık'tan
> sonra Türkçe kanala da ikiz girebilir.
