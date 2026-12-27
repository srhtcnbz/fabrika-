---
title: Sinematik belgesel modu ve stok video (Pexels)
type: subsystem
created: 2026-12-09
updated: 2026-12-27
sources:
  - code: fabrika/stock.py
  - code: brands/tema_belgesel.json
  - code: fabrika/engine.html
  - code: fabrika/standartlar.py
  - code: fabrika/kalite_kontrol.py
  - code: fabrika/main.py
  - code: fabrika/ideas.py
  - code: tests/test_stock.py
  - code: tests/test_sinema.py
  - code: tests/test_en_kanal.py
  - code: fabrika/belgesel.py
  - code: fabrika/video.py
  - code: tests/test_acilis_testi.py
  - code: tests/test_cekim_koru.py
  - code: tests/test_olu_hava.py
  - code: tests/test_yatay_stok.py
  - code: fabrika/tts.py
verified_at: a4eadd2
---

# Sinematik belgesel modu

Serhat'ın isteği (8-9 Ara): "daha sinematik, daha belgesel film gibi". Belgesel videolar yapay zekâ görseli yerine **gerçek stok çekim**
(Pexels, ücretsiz, `PEXELS_KEY` secret'ı) kullanır ve motor [[gorsel-temalar]] içindeki `tema_belgesel` markasıyla sinema diline geçer.

## Akış

1. `main.belgesel_due`: `channels.yaml` → `belgesel.slots` (şu an `all`: iki kanalda da bütün videolar). Haber ve fragman videoları hariç.
   Belgesel videoda `FABRIKA_THEME=tema_belgesel`, `ideas.CINEMA[0]=True` (senaryoya `_cinema_note`), `spec.voice_style="belgesel"` (Charon, yavaş anlatıcı; [[seslendirme]]).
2. Senarist her hook/illus/outro sahnesine `"stock": "2-4 İngilizce kelime"` yazar; `prompt` yine verilir (yedek).
3. `stock.resolve(spec, ideas._ask)`: sahne başına Pexels'ten (anahtar girilirse Pixabay'den de) en çok 6 dikey aday → numaralı ızgara (`_stok_aday.jpg`) → yapay zekâ anlatıyı gösteren adayı seçer
   (0 = hiçbiri). Hiçbiri uymazsa seçici daha genel bir arama önerir (`yeni`), bir kez daha aranır; yine uymazsa sahne görsele döner. Seçilen klipten 1080x1920, 30 fps kareler çıkarılır (`_photos/v_<hash>/`), açıklamaya Pexels kaynak satırı eklenir.
   24 Ara'dan beri dikey adayların yanına en çok 3 **yatay** aday eklenir (`stock._file_yatay`, en az 1440 satır, ortadan 9:16 kırpılır; `FABRIKA_STOCK_YATAY=0` kapatır). Seçici ızgarası adayları videodaki kadrajla gösterir.
4. Motor kareleri `window.prep(t)` ile çizimden hemen önce tek tek yükler (en fazla 8 bellekte).
5. Kalite kapısı sinema modunda hareket kurallarını yalnız uyarı sayar; sahne tavanı 8 sn ([[kalite-standartlari]]).

## Sinema görünümü (`theme.cinema`)

Sahneler arası 1 sn yumuşak (smoothstep) çapraz geçiş: önceki çekim kendi kamera hareketiyle akmaya devam eder (`cineShot`), üst/alt 128 px sinema şeridi, Lora serif yazı (ağırlık 500),
plakasız beyaz altyazı (söylenmemiş kelimeler soluk), kutusuz harf aralıklı bölüm başlığı. Punch-in, toz, el kamerası, darbe zoom, flaş yok;
`sinema` ritmi 64 bpm, SFX vuruşu yok. Uzun gerçek çekim ikiye bölünmez (`shots.split_long`).

> ⚠️ Yapay zekâ görselleri için yazılmış hareket kuralları (kamera_hareketi, saniye_hareket...) sakin gerçek çekimi "hareketsiz" sayıp
> 8 Ara'daki Ay belgeselini düşürdü. Bu yüzden `kalite_kontrol.olc` sinema modunda bunları uyarıya çevirir; yeni bir hareket kuralı eklerken
> `HAREKET_KURALLARI` kümesine de ekle.

> ⚠️ Pexels'in ilk sonucu çoğu zaman anlatıyı göstermez (lazer yerine teleskop, fosil yerine taze kabuk, tam yerine kısmi tutulma).
> Yapay zekâ seçimi kapatılırsa (`ask=None`) bu geri gelir.

> ⚠️ Öz denetim (`ideas.critique`) düzeltilmiş spec'i `validate` ile yeniden kurar: üst alanlar (`voice_style`) ve sahne kareleri kaybolur.
> Kod bunları geri koyar; sorgusu (`stock`) değişmeyen sahne aynı videoyu korur, değişen yeniden aranır. Kare listeleri denetçiye gönderilmez.

> ⚠️ `keep_stock` yalnız sorgu sayar, bulunan görüntüyü değil. Denetçi sorguyu daraltınca arama boş dönüyor ve eldeki çekim atılıyordu
> (22-24 Ara: 14 üretimin 6'sı 1-2 gerçek çekimle çıktı). `belgesel.keep_footage` aramadan sonra, yapay görselden önce çalışır ve gerçek çekim
> en az sayının altındaysa önceki turun görüntüsünü geri koyar (geçmiş canlandırması hariç).

> ⚠️ Düzeltme turu puanı düşürebilir (6 → 5). `video._render_blueprint` böyle bir turda önceki, daha yüksek puanlı sürüme döner; eşitlikte yeni sürüm kalır.
> 25 Ara'dan beri tek düzeltme turu var (puanla, düzelt, yeniden puanla): 8 üçüncü puanın hiçbiri ikinciyi geçmemişti.

> ⚠️ Senaryodaki `dur` konuşmadan uzunsa sahne sessiz bekler. Sinemada `tts._assemble` sahneyi konuşma bitişi + `NEFES` ile sınırlar (hook 0,6 sn,
> orta 1 sn, en az 2,4 sn; son sahne hariç). Konuşma bitişi ses sessizliğinden bulunur; ölçülemezse ses kesilmez.

> ⚠️ Renk ayarı parlaklığı orijinal çekimin altına düşürmesin: 25 Ara'ya kadar `saturate(.88) brightness(.97)`, 0,55 vinyet ve koyu üst geçiş
> görüntüyü soluklaştırıyordu (deneme karelerinde orta alan 129 → 109). Yeni ayarda 125. Ölçmek için aynı kareyi motor öncesi ve sonrası karşılaştır.

> ⚠️ İlk kare sorunun SONUCUNU göstermeli (`ideas._yaris`, `CRITIC_CINE` 4. madde). "Akdeniz kuruyabilir mi?" denemesi dolu denizle açılmıştı.
> Açılış yapay görselse iki örnek üretilir, vaadi daha iyi gösteren seçilir (`illus.kanca_sec`; Cloudflare kotası bittiyse tek görsel).

> ⚠️ Sahne sınırı metin uzunluğundan tahmin edilince cümle içi nefese düşebiliyor ("su | sızıyor"). Konuşma tanıma varsa sınır
> `tts._cuts_from_words` ile gerçek kelime zamanından bulunur; tahmin (`_cuts_from_silence`) yalnız yedek.

> ⚠️ `engine.html` içinde sinema yardımcısının adı `CINE()`: `C` adı 3D kodda yerel değişken olarak kullanılıyor (gölgelenme hatası).

> ⚠️ Geçişte önceki çekimi başka bir ölçekle çizmek ilk karede zıplama yapar (9 Ara, Serhat fark etti; kare farkı 3,6 → 11).
> Önceki çekimi `cineShot(p, p.dur + u)` ile, kendi hareketinin son konumunda çiz; kinetik katmanın sahne başı itmesi sinemada kapalı.
> Ease-out geçiş de ilk karede sıçratır: smoothstep kullan. Kare indeksinde `+1e-4` şart (3,8333×30 = 114,999 → aynı kare iki kez, takılma).

> ⚠️ Bölüm başlığı (`cineTag`) metni `UP()` ile, videonun diliyle (`S.lang`) büyütür. Türkçe kural sabitken İngilizce kanalın
> başlıkları "RİSES", "ANTARCTİCA" diye noktalı İ ile çiziliyordu (14 Ara'da üretilen İngilizce videolar böyle). Motorda yeni bir büyük harf
> dönüşümü gerekirse `toLocaleUpperCase('tr')` yazma, `UP()` kullan. Test: `tests/test_en_kanal.py` (node ile gerçek işlevi çalıştırır).

## Açılış A/B testi (19 Ara)

Belgesel videoların render günlüklerinde ilk saniye hareketi hep 1,1-3,2 (12-18 Ara, 45 render; eşik 8, sinema modunda yalnız uyarı): ilk çekim
gerçek çekim de olsa yapay zekâ görseli de olsa video neredeyse duran bir kareyle açılıyor. Önceki tarzda kanca ilk 0,6 sn'de hızla geri çekiliyordu
("görsel kancada takılan oranı düşmüştü", `engine.html` `sIllus`); bu hareket sinema moduna taşınmamıştı. Geçilmeyen oran belgeselde ~%25, önceki tarzda ~%31 ([[kanal-analizi]]).

- `channels.yaml` `acilis_test: true` (yalnız Türkçe kanal): `belgesel.opening_mode` belgesel videoları sırayla `hizli` / `sakin` koluna koyar
  (kanalın kuyruktaki video sayısının tekliği; günde 5 video olduğu için her yayın saati iki kola da düşer). Kol kuyruk kaydına `acilis` diye yazılır.
- `hizli` kolda `belgesel.apply_opening` render'dan hemen önce ilk sahneye `acilis: "hizli"` yazar; motor (`cineOpen`) ilk çekimi %22 yakından başlatıp
  0,7 sn'de çekimin kendi sakin yoluna oturtur. Yazı yerinde durur. Yerel ölçüm (aynı kareler, 10 fps YDIF): ilk yarım saniye 1,2 → 7,2-5,6; ilk saniye ortalaması 1,2 → 3,1; 0,7 sn'den sonrası birebir aynı.
- 25 Ara: iki kolda da açılıştaki yapay görselin yaklaşması 1,8 kat (yerel ölçüm: ilk saniye 2,35 → 2,99; en büyük kare farkı 3,4, zıplama yok). Test geçerli kalır, taban ikisinde de aynı değişti.
- Sonuç: günlük raporda ve `step=perf_table` çıktısında "🎬 Açılış testi (48 saat+)" satırı (`analytics.opening`; kol başına en az 3 doymuş video), `PERF` satırlarının son sütunu `açılış`.
  Bakılacak ölçü geçilmeyen oran ve 900'ü geçen video sayısı. Kol başına ~10 video (yaklaşık 6 gün) dolmadan karar verme. Bitirmek: `acilis_test: false` (hepsi sakin).

**27 Ara sonucu: Türkçe kanalda bütün belgesel videolar hızlı açılır** (`channels.yaml` `acilis: hizli`, `acilis_test: false`; `belgesel.opening_mode` sabit kolu testten önce okur, `tests/test_acilis_testi.py`).
Dayanak (27 Ara 09:55 TR `perf_table`, 14-117 saatlik videolar): 22-26 Ara'da hızlı 9 video medyan 609, ölü yok, toplam 6.617 izlenme / sakin 11 video medyan 53, 5 ölü, toplam 1.824
(Mann-Whitney p ≈ 0,004). Aynı yayın saatinin içinde de yön aynı: 15:30'da hızlı 991 / sakin 39, 35, 42, 23; 18:00'de hızlı 897, 859 / sakin 95, 48, 109; 13:00'te hızlı 87, 226, 2.507, 173 / sakin 59;
yalnız 20:00'de fark yok (hızlı 609, 268 / sakin 601, 720, 53). 48 saat+ satırı: hızlı 12 video, medyan 226, 1 ölü, geçilmeyen %28,8 / sakin 15 video, medyan 80, 5 ölü, geçilmeyen %23,2.
19-21 Ara'da (gerçek çekim kuralından önce, duran yapay görselle açılan videolar) kollar arasında fark yoktu (medyan 127 / 135). (unverified) Küçük örnek; sakin kolda 1-2 gerçek çekimli video daha çok (11'de 4, hızlıda 9'da 1),
ama 3+ çekimli videolarda da fark sürüyor (hızlı 8 video medyan ~730, sakin 7 video medyan 53). Ölçüt: 27 Ara'dan sonraki videolarda ölü (50 altı) oranı; 22-26 Ara'da 20 videonun 5'i.
İngilizce kanalda test hiç açılmadı, videoları sakin açılıyor; dokunulmadı.

> ⚠️ 27 Ara'dan sonra sakin kolda yeni video yok: "🎬 Açılış testi" satırındaki sakin sayıları 19-26 Ara videolarıdır, yeni hızlı videolarla karşılaştırmak dönem farkını da ölçer.
> Yeniden denemek için `acilis` satırını silip `acilis_test: true` yap; `acilis: sakin` yazmak da geçerli. `🆕 Yöntem 25ara` kıyasında 25-26 Ara videolarının yarısı sakin açılışlıdır.

> ⚠️ `acilis` alanı sahneye render'dan hemen önce yazılır (`video._render_blueprint`). Öz denetim spec'i `validate` ile yeniden kurduğu için daha erken
> yazılan sahne alanı kaybolur; yeniden denenen fikirde kol `main.generate` içindeki `ac` değişkeninden taşınır (yeni `idea` sözlüğü boş gelir).

> ⚠️ `cineOpen` 0,7 sn'den sonra tam sıfır dönmeli: önceki çekim çapraz geçişte `cineShot(p, p.dur + u)` ile çizilir, sıfırlanmayan itme ilk karede zıplatır.
> `tests/test_belgesel_kamera.py` `cineCamera` ile `cineShot` arasındaki kodu yalnız `clamp` ve `esin` tanımlıyken çalıştırır: `cineOpen` orada kalmalı, `eo`/`seg` kullanmamalı.

> ⚠️ Motoru yerelde ölçerken spec'e `ritim: "sinema"` ver (`standartlar.motor_ayarlari`). Verilmezse kinetik katman açık kalır, yazı da kayar ve
> ilk saniye hareketi 5 ölçülür; üretimdeki değer 1,2.

## Gerçek çekim oranı (22 Ara)

Türkçe kanal 12 Ara'dan beri hikâye modunda yazılıyor (`belgesel.STORY`, `ideas._story_mode`): "konuyu stok bolluğu değil hikâye belirlesin", "stock yalnızca gerçekten uygun görüntü bulunabilirse".
Sonuç: senaryo video başına 0-3 sahneye `stock` yazıyor, öz denetim (`ideas.CRITIC_CINE`: "uyumsuz stok yerine ortak tarife uygun prompt ver") bunların çoğunu siliyor. 21 Ara'nın 5 Türkçe videosu
gerçek çekimsiz, yavaş kamera hareketli yapay zekâ görselleriyle çıktı; günlük yine "sinematik belgesel (gerçek stok çekim)" yazıyor. İngilizce kanal (hikâye modu yok) o gün 4-6 sahneye `stock` yazıyordu; 25 Ara denemesinde 1'e düştü, o günden beri en az 4 kuralı orada da var (`ideas._cinema_note`, `_blueprint_idea`).
Render edilen videoda kalan gerçek çekim sahnesi sayısı 22 Ara'dan beri kaydediliyor (`analytics.footage`, günlükte `gerçek çekim: k/n sahne`); ayrıntı ve rapor satırı [[kanal-analizi]].
(unverified) Gerçek çekimin izlenmeye etkisi ölçülmedi; hikâye modunu ya da öz denetimi bu yüzden değiştirme, önce `🎥 Gerçek çekim` satırı dolsun.

**22 Ara kararı (Serhat: "Şimdi 4-6 çekime geç")**: Türkçe hikâye modunda en az 4 plan gerçek çekim (`belgesel.min_stock`, varsayılan 4, `FABRIKA_MIN_STOCK=0` eski yol).
Senaryo istemine `belgesel.stock_rule()` eklenir ("stok yalnız gerçekten uygunsa" cümlesi bu kurala taşındı); ilk denemede 4'ten az `stock` varsa `belgesel.issue` taslağı
geri çevirir (ikinci deneme serbest, video düşmesin). Öz denetim notu uyumsuz stoğu önce daha somut sorguyla değiştirmeyi ister; denetçi yine de 4'ün altına indirirse
`belgesel.keep_stock` sildiği sorguları (geçmiş canlandırması hariç) geri koyar, çekilmiş kareler de geri bağlanır. `tests/test_min_stock.py`.
(unverified) Bedel: denetçinin "ilgisiz" bulduğu bir çekim geri gelebilir.

> ⚠️ Günlükteki "bu video: sinematik belgesel (gerçek stok çekim)" satırı yalnız modu söyler, videoda gerçek çekim olduğunu göstermez. Gerçek sayı için
> `gerçek çekim: k/n sahne` satırına ya da `perf_table`'ın `gerçek` sütununa bak.

## Ölçüm

`perf_table` çıktısında belgesel videolar `seri [belgesel]` diye işaretlenir; aynı gün, aynı saatlerdeki diğer videolarla izlenme ve
izlenme oranı karşılaştırılır. Önizleme adımı (`step=preview`) belgesel modu açıksa belgesel üretir.

> ⚠️ YouTube Shorts ekranında y ~1450'den aşağısını kanal adı, başlık ve düğmeler kapatır (1920 üzerinden). Buraya yazı koyma: bilgi kartı
> (`cineFact`) 1457'deydi ve hiç okunmuyordu (22 Ara, Serhat fark etti); artık altyazının üstünde (`CAP_Y - 146`). Altyazı 1392'de.
