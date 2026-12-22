# Fabrika -- documentation

Tek pipeline, çok kanal, PC'siz otomatik kısa video üretimi ve yayını (GitHub Actions + Telegram).

This directory is a wiki maintained by an LLM: linked markdown pages, nothing outside the
repository. The rules are in [`CLAUDE.md`](CLAUDE.md).

## Start here

1. [[calisma-akisi]] -- bir çalışmada ne olur, video nasıl üretilip yüklenir
2. [[3d-motor]] -- videoların gerçekçi 3D sahneleri nasıl çiziliyor

Wiki çalıştıkça büyür: yeni bir bölümde çalışıldığında o bölümün sayfası eklenir.

---

## concepts

(henüz sayfa yok)

## architecture

- [[calisma-akisi]] -- review → publish → generate → publish sırası, onaylı/otomatik yayın

## subsystems

- [[maskot]] -- Prizma: konuşmayla senkron ağızlı kanal maskotu
- [[yapay-zeka-gundemi]] -- resmî yapay zekâ duyurularından günde en fazla bir haber videosu (deneme)
- [[sinema-belgesel]] -- sinematik belgesel modu: gerçek Pexels çekimi, yapay zekâ stok seçimi, çapraz geçiş, günde 2 belgesel
- [[rekor-rakipler]] -- rekor kıran rakip Shorts taraması: günlük, kanal büyüklüğüne göre kat, kalıplar senaryo istemine
- [[kanal-yapisi]] -- seriler, oynatma listeleri, Fabrika + Grokbot ortak yapı
- [[ikiz-video]] -- iki kanal birbirinin iyi giden videosunu aynı çekimlerle kendi dilinde yayınlar (yarı yarıya)
- [[kanal-analizi]] -- YouTube verisiyle günlük rapor ve izleyiciden öğrenme
- [[kalite-standartlari]] -- viral Shorts ölçülebilir kalite eşikleri + render sonrası otomatik kalite kontrol
- [[gorsel-temalar]] -- her gün farklı görsel tema (poster, radar, hologram, arşiv, blueprint)
- [[seslendirme]] -- doğal Türkçe seslendirme, sahne senkronu, ses karışımı
- [[3d-motor]] -- three.js ile gerçekçi 3D sahneler (s3d): ortamlar, gezegenler, hareket, hız
- [[illustrasyonlar]] -- Cloudflare FLUX illüstrasyonları, BrokenVideo ve min_score kalite kapıları
- [[gorseller]] -- Wikimedia Commons fotoğrafları (lisans, önbellek, kaynak) + altyazı bandı düzeltmesi

## decisions

(henüz sayfa yok)

## reference

(henüz sayfa yok)

## operations

- [[teknoloji-radari]] -- haftalık yenilik araştırması, Telegram raporu

## history

- [[gelisim-gunlugu]] -- günlük küçük iyileştirmeler (render paralelleştirme, ölçümler, öneriler)

---

## Using this wiki

```
/docs-sync     right after a deploy or release -- reads only what changed since verified_at
/docs-lint     integrity check (orphans, broken links, broken sources, stale, unverified)
/docs-query    ask the docs. If it is not there, the answer says so
/docs-status   commits not yet reflected, stale pages, recent work
```

Every page carries `verified_at`, the commit it was checked against. Change code, run
`/docs-sync`.
