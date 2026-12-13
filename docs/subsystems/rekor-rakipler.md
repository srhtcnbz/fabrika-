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
verified_at: d72d218
---

# Rekor kıran rakip Shorts ölçümü

Serhat (13 Ara): "İzlenme rekorları kıran videoları ölçmüyorsun". Kendi videolarımızı ölçmek ([[kanal-analizi]]) neyin
çalışmadığını söyler; neyin *patladığını* rakipler söyler.

- Günde bir kez, ilk `generate` çalışmasında `outliers.run` 18 nişten 4'ünü (dönüşümlü) YouTube'da arar: Türkçe, ≤ 3 dk,
  son 21 gün, en az 30.000 izlenme.
- Puan: **kat** = izlenme / kanal abonesi (abone tabanı en az 1.000) ve günlük hız. Küçük kanalın patlaması algoritmanın konuyu
  sevdiğini gösterir; büyük kanalın izlenmesi abone tabanından gelir.
- Kayıtlar 45 gün tutulur (`meta["outliers"]`), yapay zekâ konu/başlık/kanca kalıplarını çıkarır, en iyi 10 rekor + kalıplar
  senaryo istemine (`ideas.OUTLIER`) ve yeni rekorlar Telegram'a gider. Kural: konu ve kalıp alınır, başlık ve metin kopyalanmaz.
- Elle çalıştırma: `step=outliers`.

> ⚠️ Kota: `search.list` 100 birim, video yükleme 1.600 birim, günlük sınır 10.000. Günde 5 yükleme 8.000 birim yer; tarama 4 sorgu
> (~400 birim) ile sınırlı tutulmalı. Sorgu sayısını artırma.

> ⚠️ `generate` içinde `meta` yerel kopyası sonradan kaydediliyor: tarama sonucu `meta["outliers"] = outliers.run(...)` ile yerel kopyaya
> da yazılmalı, yoksa sonraki `save_meta(meta)` taramayı siler.

## İlk tarama (13 Ara) ne gösterdi

Rekorların çoğu 13-31 sn; konular: pratik "biliyor muydun" bilgileri, tehlike uyarısı ("derin sularda sakın yüzmeyin"), vücut denemeleri
("30 saniye bunu yap"), Türk/dünya tarihi anları (Muavenet 1915, Napolyon), uzay karşılaştırması (gezegenler Dünya-Ay arasına sığar mı).
