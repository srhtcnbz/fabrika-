---
title: Gerçek fotoğraflar (Wikimedia Commons) ve altyazı bandı
type: subsystem
created: 2026-11-24
updated: 2026-11-27
sources:
  - code: fabrika/photos.py
  - code: fabrika/video.py
  - code: fabrika/spec.py
  - code: fabrika/ideas.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/render_scenes.py
  - code: tests/test_photos.py
  - code: tests/fixtures/photo_smoke_spec.json
  - code: tools/smoke_frames.py
  - ext: https://commons.wikimedia.org/w/api.php
  - ext: https://meta.wikimedia.org/wiki/User-Agent_policy
verified_at: 76c3cdf
---

# Gerçek fotoğraflar ve altyazı bandı

Sahneler konuyla ilgili gerçek fotoğrafları **Wikimedia Commons**'tan alır; uzay/gökyüzü aramasında Commons'ta uygun sonuç yoksa **NASA Görüntü ve Video Kütüphanesi** (images-api.nasa.gov, anahtarsız) denenir (11 Ara). Ücretli/anahtarlı görsel üretici yok
(Gemini görsel modelleri ücretsiz katmanda 429 / limit 0 verdi; eklenmedi). Görünüm anahtarı için [[gorsel-temalar]], 3D kartlar için [[3d-motor]].

## Nasıl çalışır
1. Fikir üreten LLM `fabrika/ideas.py` DSL'inde İngilizce, çok somut `search` yazar (eser/kişi/yer/hayvan + gösterilen şey). Üç kullanım:
   s3d `objects` içinde `{"k":"photo"}` (çerçeveli 3D kart), diagram `elements` içinde `{"k":"photo"}` (2B kart: yuvarlak çerçeve, gölge, ton ayarı),
   sahne alanı `bg_photo` (hook/diagram/compare/fact: koyulaştırılmış Ken Burns + paralaks arka plan). Doğrulama: `fabrika/spec.py` (`photo`, `bg_photo`).
2. `fabrika/video.py` `_render_blueprint` içinde `photos.resolve(spec)` **öz denetim kontak sayfasından önce** çalışır (denetçi fotoğrafı görsün);
   öz denetim sahneleri değiştirirse yeniden çalışır. Aramalar `fabrika/_photos/` önbelleğine iner.
3. Render yalnızca önbelleği okur (`photos.photo_map`) ve `full["photos"]` olarak motora verir; `engine.html` `init` fontlar gibi fotoğrafları bekleyerek yükler
   (ilk kare boş kalmaz). Spec'e yol yazılmaz, bu yüzden kuyruktaki spec temiz kalır.
4. Kaynaklar `idea["caption"]` sonuna "Görseller (Wikimedia Commons): • yazar (lisans) sayfa-URL" bloğu olarak eklenir ve `idea["photo_credits"]` listesine yazılır;
   kuyrukta `caption` YouTube açıklaması olarak gider (`fabrika/main.py`, `fabrika/publish_yt.py`). Blok tekrar çalışınca çoğalmaz, yenilenir.

## Lisans ve kaynak
- Kabul: Public domain / PD / CC0 / CC BY. Ret: CC BY-SA, NC, ND, GFDL, lisans alanı boş/bilinmeyen (`photos.license_ok`, sıkı regex + `sa|nc|nd` işareti).
- Boyut: orijinal en az 500x400; indirilen görüntü JPEG/PNG/WebP başlığı okunabilmeli ve aynı sınırı geçmeli (Pillow gerekmez, `photos.image_info`).
- Kayıt: yazar (ilk `;`/` - ` parçası, 45 karaktere kısaltılır) + lisans + Commons sayfa URL'si. Video başına en çok 4 farklı arama.

## NASA (ikinci kaynak)
- Yalnız `photos.nasa_topic` (gezegen, ay, güneş, galaksi, roket, teleskop, Cassini, Apollo...) eşleşen aramalar gider; diğer konularda NASA araması ilgisiz sonuç getirebilir.
- `photos.nasa_ok`: görsel + NASA merkezi (`center`) dolu + başlık/açıklama/anahtar kelimede telif (©, courtesy, Getty...), kişi (astronot, portre, ekip) ya da logo/arma işareti yok
  (NASA görsel kullanım rehberi: üçüncü taraf telifi, tanınabilir kişi ve logolar istisna). Dosya: `~large.jpg`, yoksa `~medium`, `~orig`.
- Kayıt: `NASA/<merkez> (Public domain (NASA)) https://images.nasa.gov/details/<id>`; açıklama başlığı kaynağa göre "Görseller (NASA)" ya da "(Wikimedia Commons, NASA)".
- Fail-open: NASA hatası sessizce atlanır. Kapatma: `FABRIKA_NASA=0`. Test: `step=imgtest` Telegram'a bir NASA örneği de atar.

## Önbellek
`fabrika/_photos/<arama-slug>-<sha1[:8]>.jpg|png|webp` + yanındaki `.json` (lisans, yazar, sayfa). Dosya adı aramadan türer, aynı arama yeniden indirilmez.
Dizin `.gitignore`'da; görsel commit edilmez. `render_scenes._open` yalnızca `fabrika/` altını sahte `http://fabrika.local/` kökünden sunar, bu yüzden önbellek orada olmak zorunda.
> ⚠️ `fabrika/_photos/` git'te yok ve Actions önbelleğine eklenmedi: temiz kopyada her video kendi aramalarını yeniden indirir (1280 px küçük resim) (unverified: Actions çalışması denenmedi).

## Fail-open
Sonuç yok, lisans uygun değil, görüntü küçük/bozuk, HTTP hatası, zaman aşımı, 75 sn toplam süre sınırı: o fotoğraf atılır, çizim sahne aynen çizilir; hiçbir hata
render yoluna fırlamaz (`photos.resolve`, `video._photos_step`). s3d'de fotoğraf yoksa boş bırakılır, sahte kutu çizilmez. Kapatma: `FABRIKA_PHOTOS=0` ya da kanal `video.photos: false`.
`fabrika/example_spec.json` fotoğraf istemez (ağsız kuru koşu).

## Otomatik öneri
Spec'te hiç arama yoksa `photos.add_suggestion` başlık/kanca/iddialardan tek bir İngilizce arama türetir: bilinen somut konular tablosu (kara delik, Mars, balast...) ya da
Türkçe harf içermeyen açık özel ad (+ sayı). Emin değilse eklemez. 3D arka planı olmayan kancaya, yoksa ilk diagram'a `bg_photo` olarak bağlanır. Yedek şablon (`fallback`) için çalışmaz.

## Altyazı bandı (hata düzeltmesi, classic dahil)
Ballast "Tren yükü yayılıyor" sahnesinde ölçü yazısı ("yük geniş alana yayılır") sahne altyazısının üstüne biniyordu: etiketler `y<=1370`'e kıstırılıyor, `caption()` 1200'de,
`wordCaps` 1250'de çiziliyordu. Şimdi `engine.html`'de ortak sabitler var: `BAND_TOP`=1154 (band 1154-1360, Shorts güvenli alanı), `LAB_MAX`=1096 (etiket merkezi),
`DIM_MAX`=1130 (ölçü çizgisi kesilir, yazısı çizgi boyunca yukarı kayar ve modele yine işaret eder). `caption()` ve `wordCaps` koyu yuvarlak plakayla çizilir;
2.5B diyagram modeli bandın üstüne sığacak şekilde biraz küçüldü (yükseklik sınırı 1100 -> 870 px). `words` varken büyük caption çizilmez (s3d'de üst etiket); kanca başlığı
yukarıda, kanca altyazısı 1320'de kalır. 3D etiketler de aynı `LAB_MAX` ile sınırlı.
> ⚠️ Fotoğraf 2B kartı da bandın üstünde kalır (`BAND_TOP-24`); yeni ekran öğeleri 1154-1360 arasına konmamalı.
> ⚠️ `steps` sahnesinde 4 madde + caption/kelime altyazısı hâlâ bandın üstüne taşabilir (kart alt kenarı ~1235); bu turda değişmedi.

## Doğrulama
`tests/test_photos.py` (requests taklit, ağ yok): lisans süzgeci, küçük/bozuk görüntü, fail-open, önbellek, kaynak biçimi, spec, otomatik öneri.
Duman testi: `PYTHONPATH=. python tools/smoke_frames.py tests/fixtures/photo_smoke_spec.json ÇIKTI 1.5,6,12,15.5 --fetch` (canlı Commons; ağ yoksa çizimle devam eder).
Maliyet (bu kutu, kare + JPEG kodlama): fotoğraflı kanca +~70 ms, fact +~30 ms, diyagram kartı +~47 ms; arka plan tuvali init'te bir kez derecelendirilir, kare başı yalnız `drawImage`. Tam `example_spec` (737 kare @ 30 fps, 4 işçi, ses yok, fotoğraf yok): 259.5 sn (önceki realistic ölçüm 298.6 sn).
