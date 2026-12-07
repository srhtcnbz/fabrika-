---
title: Yapay Zekâ Gündemi (resmî duyuru haberleri)
type: subsystem
created: 2026-12-07
updated: 2026-12-07
sources:
  - code: fabrika/ai_haber.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: channels.yaml
  - code: tests/test_ai_haber.py
verified_at: 6da1a5a
---

# Yapay Zekâ Gündemi

Yapay zekâ şirketlerinin **resmî** duyurularından günde en fazla bir haber videosu. Serhat'ın önerisi (6 Aralık 2026);
`channels.yaml` içindeki `ai_haber: {enabled, after, until}` ile açılır, `until` tarihine kadar deneme olarak çalışır.

## Akış

1. `main.generate` günün `after`. videosundan sonra `ai_haber.due` ile bakar: bugün haber videosu yapılmadıysa `ai_haber.find` çağrılır.
2. `find` günde **bir kez** Claude'u web araçlarıyla çalıştırır (`ask_web`, 40 tur): `SOURCES` içindeki resmî sayfaları açar,
   son `MAX_AGE_DAYS` (3) günden tek bir duyuru seçer, sonucu `meta["ai_haber"]` içinde önbelleğe alır.
3. `valid` kodla denetler: bağlantı resmî alan adında, tarih son 3 gün içinde, en az 3 olgu, `meta["ai_haber_used"]` içinde değil.
   Şart sağlanmazsa haber videosu **yapılmaz**; o çalışma normal seri videosu üretir.
4. `ideas._haber_note` senaryo istemine haber bloğunu ekler (yalnız sayfadaki olgular; logo/arayüz/gerçek kişi yok).
5. `ai_haber.finish` seriyi işaretler, kaynak bağlantısını açıklamaya ekler, görsel tariflerinden şirket/ürün adlarını siler.

## Tuzaklar

> ⚠️ **Geliştiren kurum ≠ yayımlayan site.** 7 Aralık'ta Hugging Face blogundaki Alibaba Qwen4 duyurusu "Hugging Face Qwen4'ü duyurdu"
> başlığıyla yayınlandı. `site` alan adından, `sirket` (geliştiren) modelden gelir; senaryoya ikisi de verilir.

> ⚠️ Seri seçici (`series.pick`) "Yapay Zekâ Gündemi"ni görmemeli: haber olmadan bu seriden video üretir. `main.generate` seriyi
> seçiciye vermeden önce listeden çıkarır.

> ⚠️ `ideas._ask(web=True)` 20 tur / 10 dk ile sınırlı; 8 şirket sayfası + duyuru sayfası için yetmez. `ai_haber.ask_web` kullan.

> ⚠️ Yayınlanan videonun başlığı Fabrika'dan düzeltilemez (düzenleme adımı yok); hatalı başlık YouTube Studio'dan elle düzeltilir.

## Ölçüm

`perf_table` adımı (bkz. [[kanal-analizi]]) seri ve haber bağlantısını yazar; deneme sonunda serinin izlenmesi ve
kaydırmadan izleyen oranı diğer serilerle karşılaştırılır.
