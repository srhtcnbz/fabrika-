---
title: Gerçek 3D motor (s3d sahneleri, three.js)
type: subsystem
created: 2026-11-20
updated: 2026-11-24
sources:
  - code: fabrika/shots.py
  - code: fabrika/engine3d.js
  - code: fabrika/engine.html
  - code: fabrika/render_scenes.py
  - code: fabrika/spec.py
  - code: fabrika/ideas.py
  - code: fabrika/assets3d/KAYNAK.txt
verified_at: 3bb9cb3
---

# Gerçek 3D motor

`s3d` sahneleri three.js (r170, MIT, `fabrika/vendor/`) ile WebGL'de çizilir; 2D motor (`fabrika/engine.html`)
bu kareyi kendi tuvaline büyüterek çizer, üstüne etiket, altyazı ve ilerleme çubuğu ekler. Her şey sahne zamanı `u`'nun
fonksiyonudur, saat kullanılmaz; kare kare render deterministiktir.

- Ortamlar (`env`): `space`, `ocean`, `sky`, `studio` (`fabrika/engine3d.js` `environment`).
- Nesneler: prosedürel gezegenler (`earth`, `mars`, `venus`, `jupiter`, `saturn`, `neptune`, `moon`, `sun`, `ice`, `lava`, `rock`),
  temel geometriler, parçacıklar, yörünge çizgisi, ok. Hareket: `spin`, `orbit`, `move`, `grow`, `bob`, `at`.
- Gerçek dokular: Dünya (gündüz haritası, normal, okyanus parlaklığı, bulut) ve Ay `fabrika/assets3d/` içinden
  (NASA kaynaklı, three.js örnekleri). `studio` ve `sky` ortamları Poly Haven HDRI'larıyla (CC0) aydınlatılır. Dokular `setup`
  sırasında yüklenir; yüklenemezse prosedürel dokuya düşülür.
- `hook` sahnesi de `env`/`objects` alabilir: ilk kare 3D açılır, kanca yazısı üstüne biner.
- Kelime kelime altyazı: sahnede `words` (`[[başlangıç, bitiş, kelime]]`, sahne saniyesi) varsa `engine.html` `wordCaps`
  3-4 kelimelik öbekler çizer, konuşulan kelime turuncu ve hafif büyür; sahne `caption`'ı üstte küçük etiket olur (`topTag`).
- Kamera verilmezse en büyük nesne ekran genişliğine sığdırılır (`build`).
- Doğrulama `fabrika/spec.py` `_obj3d`; Claude'a anlatım `fabrika/ideas.py` `DSL` içinde.

> ⚠️ ES modülleri `file://` üzerinden yüklenmez. `fabrika/render_scenes.py` `_open`, motoru sahte
> `http://fabrika.local/` kökünden Playwright `route` ile sunar. engine.html'i doğrudan dosyadan açmak 3D'yi bozar.

- Kare hızı: varsayılan 30 fps (`render_scenes.FPS`). İsteğe bağlı `channels.yaml` `video.fps` (ör. 24) ya da `spec["fps"]`
  ile düşürülebilir; kare sayısı ve Actions süresi orantılı azalır (`fabrika/fps.py` `resolve_fps`). Varsayılan değişmedi.
  Motor ağız zarfını `S.fps || 30` ile okur (`fabrika/engine.html` `mascot`).

> ⚠️ GPU'suz sunucuda WebGL yalnızca SwiftShader ile çalışır: Chromium `--use-angle=swiftshader --enable-unsafe-swiftshader`
> bayrakları olmadan `WebGLRenderer` oluşturulamaz.

> ⚠️ Yazılımsal WebGL yavaştır: 1080x1920'de kare başına ~0,7-1 sn. Bu yüzden iç render ölçeği `RS = .72` ve bloom
> çeyrek çözünürlükte; kare ~0,4-0,7 sn. 30 sn'lik video ≈ 6-8 dk. Workflow zaman aşımı 40 dk'ya çıkarıldı.

> ⚠️ Dikey (9:16) kadrajda yatay görüş açısı dardır; dikey FOV 40 iken gezegen ekrandan taşıyordu. Varsayılan FOV 60
> ve otomatik çerçeveleme bunun için var.

> ⚠️ Dokular eşzamansız yüklenir; `setup` bitmeden render edilirse ilk kareler dokusuz çıkar. `init` bu yüzden `await E3.setup`.

> ⚠️ İlk sahnede (kanca) siyahtan açılma yapılmaz: ilk kare siyah olursa izleyici kaydırıp geçer ve kapak karesi boş görünür.

> ⚠️ Shorts arayüzü videonun alt ~%25'ini (başlık, kanal adı, "tanıt" balonu) ve sağdaki butonlarla sağ ~%15'ini kapatır.
> Altyazı bu yüzden y≈1250'de ve x 70-870 arasında (`engine.html` `CAP_Y`, `CAP_X`, `CAP_W`); etiketler y≤1150, x≤880.
> Önemli hiçbir yazıyı y>1400'e ya da sağ kenara koyma.

## Yerleşim ve kadraj

- **Kahraman nesne:** nesnede `"hero": true` (yoksa ilk katı nesne). `engine3d.js` `frameHero` her karede kamerayı kahramanın
  gerçek boyutuna (Box3, ekrana bakan en/boy) göre uzaklaştırır/yaklaştırır: ekran genişliğinin %34-56'sı; ardından bakış noktasını
  kaydırıp kahramanı üst-ortaya (NDC x≈-0.08, y≈0.26) taşır — altyazı ve Shorts butonlarından uzak.
- **Çakışmasız yerleşim:** `engine.html` `LAY` her karede boşaltılır; altyazı bandı, üst başlık, kanca yazısı ve maskot `reserve` edilir.
  Etiketler `freeSpot` ile ilk boş adaya konur; boş yer yoksa etiket çizilmez (üst üste binmiş etiketten iyidir).

> ⚠️ Kahraman boyutu `userData.r`'den alınmamalı (varsayılan 1; kutu ve halkalı gezegende yanlış). Bounding sphere de kutuda fazla büyük
> çıkıp nesneyi küçültüyordu; ekrana bakan Box3 en/boyu kullanılır.

## Çekim bölme

`fabrika/shots.py` seslendirmeden sonra 4,6 sn'den uzun `s3d`/`illus` sahnelerini kelime sınırında iki çekime böler (ses değişmez).
s3d'de ikinci çekim (`shot: 2`, `t0`) aynı sahneyi 38° farklı açıdan ve daha yakından gösterir, nesne animasyonu kaldığı yerden sürer;
illus'ta kamera hareketi değişir. İkinci çekim sert kesmeyle başlar (kararma yok).

> ⚠️ Bölme TTS'ten ÖNCE yapılırsa süreler ve kelime zamanları henüz kesin değildir; `video.py` içinde `tts.synth`'ten hemen sonra çağrılır.
