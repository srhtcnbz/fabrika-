---
title: Rekor kıran rakip Shorts ölçümü
type: subsystem
created: 2026-12-13
updated: 2026-12-13
sources:
  - code: fabrika/outliers.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: tests/test_outliers.py
verified_at: aebb52b
---

# Rekor kıran rakip Shorts ölçümü

Serhat (13 Ara): "İzlenme rekorları kıran videoları ölçmüyorsun". Kendi videolarımızı ölçmek ([[kanal-analizi]]) neyin
çalışmadığını söyler; neyin *patladığını* rakipler söyler.

- Günde bir kez, ilk `generate` çalışmasında `outliers.run` iki pazarı tarar: **TR** (18 nişten 3'ü, Türkçe, en az 30.000 izlenme)
  ve **GLOBAL** (16 İngilizce nişten 3'ü, en az 300.000 izlenme). Hepsi ≤ 3 dk, son 21 gün. Pazar başına 300 kayıt tutulur.
- Puan: **kat** = izlenme / kanal abonesi (abone tabanı en az 1.000) ve günlük hız. Küçük kanalın patlaması algoritmanın konuyu
  sevdiğini gösterir; büyük kanalın izlenmesi abone tabanından gelir.
- Kayıtlar 45 gün tutulur (`meta["outliers"]`), yapay zekâ konu/başlık/kanca kalıplarını çıkarır, en iyi 10 rekor + kalıplar
  senaryo istemine (`ideas.OUTLIER`) ve yeni rekorlar Telegram'a gider. Kural: konu ve kalıp alınır, başlık ve metin kopyalanmaz.
- Elle çalıştırma: `step=outliers`.

> ⚠️ Kota (13 Ara'da doğrulandı, YouTube belgeleri): `search.list` ve `videos.insert` artık kendi kovalarında, her biri günde 100 çağrı;
> diğer her şey 10.000 birimlik ortak kovada. Eski "yükleme 1.600 birim" hesabı geçersiz. Tarama günde 6 arama yapar.

> ⚠️ `generate` içinde `meta` yerel kopyası sonradan kaydediliyor: tarama sonucu `meta["outliers"] = outliers.run(...)` ile yerel kopyaya
> da yazılmalı, yoksa sonraki `save_meta(meta)` taramayı siler.

## İlk tarama (13 Ara) ne gösterdi

Rekorların çoğu 13-31 sn; konular: pratik "biliyor muydun" bilgileri, tehlike uyarısı ("derin sularda sakın yüzmeyin"), vücut denemeleri
("30 saniye bunu yap"), Türk/dünya tarihi anları (Muavenet 1915, Napolyon), uzay karşılaştırması (gezegenler Dünya-Ay arasına sığar mı).

## Global ilk tarama (13 Ara)

1.300-1.900 aboneli kanallar 1-2 milyon izlenme alıyor: "Bütün çöpü uzaya atsak ne olur?", "Güneş olmasa ne kadar yaşardık?",
"Antik insanlar şekeri nasıl yaptı?", "Mektuplar casuslara karşı neden mühürlenirdi?". Ortak kalıp: tek bir merak sorusu
(ne olurdu / ne kadar / nasıl yaptılar) ve süreç ya da sonuç gösteren görüntü. Global pazar Türkiye'nin çok üstünde izlenme taşıyor.

## İngilizce kanal

`promptlab_en` (PromptLab Facts) senaryoda yalnız GLOBAL listeyi görür (`outliers.note(meta, "en")`); Türkçe kanalın performans
verisi, notları ve başlık geçmişi ona verilmez (`main.generate` içinde `primary`).
