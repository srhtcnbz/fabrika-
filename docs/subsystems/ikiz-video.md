---
title: İkiz video: aynı video iki dilde
type: subsystem
created: 2026-12-22
updated: 2026-12-22
sources:
  - code: fabrika/ikiz.py
  - code: fabrika/main.py
  - code: fabrika/video.py
  - code: channels.yaml
  - code: tests/test_ikiz.py
verified_at: 506945a
---

# İkiz video

Serhat (22 Ara): "neden kanallardaki videolar farklı, aynı videoları kullansak ya?" İngilizce kanal ([[kanal-yapisi]], `ikiz: true`)
artık önce Türkçe kanalın videosunu taşır: aynı sahneler, aynı stok çekimler, İngilizce seslendirme ve metin.

1. Türkçe video üretilirken `ikiz.tarif` seslendirmeden önceki son senaryoyu alır, stok sorgusunu seçilmiş çekimin kimliğiyle
   (`pexels:<id>` / `pixabay:<id>`) değiştirir; `ikiz.sakla` bunu `meta["ikiz"]` deposuna koyar (en çok 60 kayıt, 21 gün).
   Düşük puanlı, haber, fragman ve tarihe bağlı (Gökyüzü Takvimi) videolar saklanmaz.
2. İngilizce üretimde `ikiz.sec` en değerli kullanılmamış kaydı seçer: 24 saatini dolduran video izlenmesiyle, ölçülmemiş video 300 (kanal
   medyanı) sayılarak sıralanır. Yani tutmuş video öne geçer, ölmüş video sona kalır.
3. `ikiz.cevir` yalnız metin alanlarını çevirir; çekim, süre ve hareket koddan kopyalanır. Çeviri bozuksa, depo boşsa ya da LLM cevap
   vermezse kanal kendi videosunu üretir. Türkçeye özgü içeriği çevirmen `skip` ile atlatır.
4. İkizde öz denetim çalışmaz (Türkçesi denetlendi); puan kaynaktan gelir. `perf_table`'da kalıp sütunu `ikiz` yazar.

> ⚠️ Yayınlanan videonun `spec`'i kuyruktan silinir ve videonun kendisi depodan kalkar: 22 Ara öncesi videoların tarifi yok, ikizlenemez.

> ⚠️ Tarif seslendirmeden ÖNCE alınmalı: `tts.synth` süreleri uzatır, `shots.split_long` sahneleri ikiye böler; sonrasında alınan tarif
> ikinci kez bölünür.

> ⚠️ Kare yolları (`frames`, `src`) başka çalışmada yoktur; saklanırsa sahne siyah kalır. `ikiz.GECICI` listesi bunları atar.
