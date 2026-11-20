---
title: Gerçek 3D motor (s3d sahneleri, three.js)
type: subsystem
created: 2026-11-20
updated: 2026-11-20
sources:
  - code: fabrika/engine3d.js
  - code: fabrika/engine.html
  - code: fabrika/render_scenes.py
  - code: fabrika/spec.py
  - code: fabrika/ideas.py
verified_at: 19221a0
---

# Gerçek 3D motor

`s3d` sahneleri three.js (r170, MIT, `fabrika/vendor/`) ile WebGL'de çizilir; 2D motor (`fabrika/engine.html`)
bu kareyi kendi tuvaline büyüterek çizer, üstüne etiket, altyazı ve ilerleme çubuğu ekler. Her şey sahne zamanı `u`'nun
fonksiyonudur, saat kullanılmaz; kare kare render deterministiktir.

- Ortamlar (`env`): `space`, `ocean`, `sky`, `studio` (`fabrika/engine3d.js` `environment`).
- Nesneler: prosedürel gezegenler (`earth`, `mars`, `venus`, `jupiter`, `saturn`, `neptune`, `moon`, `sun`, `ice`, `lava`, `rock`),
  temel geometriler, parçacıklar, yörünge çizgisi, ok. Hareket: `spin`, `orbit`, `move`, `grow`, `bob`, `at`.
- Kamera verilmezse en büyük nesne ekran genişliğine sığdırılır (`build`).
- Doğrulama `fabrika/spec.py` `_obj3d`; Claude'a anlatım `fabrika/ideas.py` `DSL` içinde.

> ⚠️ ES modülleri `file://` üzerinden yüklenmez. `fabrika/render_scenes.py` `_open`, motoru sahte
> `http://fabrika.local/` kökünden Playwright `route` ile sunar. engine.html'i doğrudan dosyadan açmak 3D'yi bozar.

> ⚠️ GPU'suz sunucuda WebGL yalnızca SwiftShader ile çalışır: Chromium `--use-angle=swiftshader --enable-unsafe-swiftshader`
> bayrakları olmadan `WebGLRenderer` oluşturulamaz.

> ⚠️ Yazılımsal WebGL yavaştır: 1080x1920'de kare başına ~0,7-1 sn. Bu yüzden iç render ölçeği `RS = .72` ve bloom
> çeyrek çözünürlükte; kare ~0,4-0,7 sn. 30 sn'lik video ≈ 6-8 dk. Workflow zaman aşımı 40 dk'ya çıkarıldı.

> ⚠️ Dikey (9:16) kadrajda yatay görüş açısı dardır; dikey FOV 40 iken gezegen ekrandan taşıyordu. Varsayılan FOV 60
> ve otomatik çerçeveleme bunun için var.
