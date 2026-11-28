---
title: Maskot Prizma
type: subsystem
created: 2026-11-22
updated: 2026-11-24
sources:
  - code: fabrika/assets3d/robot.glb
  - code: fabrika/engine3d.js
  - code: fabrika/engine.html
  - code: fabrika/render_scenes.py
  - code: fabrika/video.py
  - code: assets/prizma_referans.png
verified_at: 76c3cdf
---

# Maskot Prizma

Kanalın simgesi olan kristalden türetilmiş, gözlü, meraklı karakter. Kodla çizilir (`fabrika/engine.html` `mascot`), her sahnenin
üstüne küçük olarak biner. Yeri sabit değil: `placeMascot` aday köşelerden (sol/sağ üst, sol/sağ alt; Shorts'un kapalı alanları dışında)
en az çakışanı seçer — 3D'de kahraman nesnenin ekran kutusu, diyagramda yüzlerin doluluk maskesi (`occMask`), ayrıca altyazı bandı,
üst başlık ve kanca yazısı rezervasyonları (`LAY`) hesaba katılır. Seçilen kutu `reserve` edilir, etiketler ona da çarpmaz.

- İfade (`mood`): kanca → şaşkın sonra meraklı; "!" içeren/fact sahnesi → şaşkın; "?" içeren → düşünceli (baloncuklar); outro → mutlu.
- Ağız gerçekten konuşmayla senkron: `render_scenes.mouth_envelope` seslendirmenin (müzikten ÖNCE) kare başına ses düzeyini çıkarır,
  `spec["mouth"]` ile motora gider (`fabrika/video.py`).
- Göz kırpma, süzülme, hafif sallanma zamanın fonksiyonu (deterministik). `channels.yaml` `video.mascot: false` kapatır.
- Grokbot'un aynı karakteri kullanması için referans: `assets/prizma_referans.png`.

> ⚠️ Ağız zarfı birleşik ses (müzik+ses) üzerinden alınırsa müzikte de konuşuyor gibi açılır; zarf yalnızca seslendirmeden alınmalı.

> ⚠️ Prizma bize ait özgün bir tasarım; bilinen bir karaktere benzetilmemeli.

> ⚠️ Diyagram sığdırması (`fit3`) maskot yerleşiminden ÖNCE çalışmalı; aksi halde sahnenin ilk karesinde maske yoktur ve maskot ikinci karede zıplar.

## Anlatıcı robot (3D)

`{"k":"robot"}` sahneye CC0 lisanslı animasyonlu robotu (RobotExpressive, Quaternius; `fabrika/assets3d/robot.glb`) koyar.
Motor robotu kamera uzayında ekranın alt köşesine sabitler (dünya `pos` yok sayılır), kahraman nesneyi öbür yana kaydırır; robot olan sahnede Prizma çizilmez.
Hareketler: Wave, Yes, No, ThumbsUp, Jump, Dance, Idle, Walking, Punch (`act` ya da `acts: [[saniye, hareket]]`), yüz: Surprised/Sad/Angry.

> ⚠️ Robotun deri (skinned) mesh'i ilk karede kemik matrisleri hesaplanmadan ölçülürse kutu yanlış çıkar (robot ya nokta kadar ya dev görünür). Boyu sabit: 4,45 birim (`RH`).

> ⚠️ Robotun yüzü (büyük siyah gözler) model eksenine göre +Z'ye bakar; `rotateY(Math.PI)` eklenirse izleyici sırtını görür.

> ⚠️ Animasyon `mixer.update(delta)` ile değil, sahne saniyesine göre `action.time` ayarlanarak çizilir: kareler 4 paralel işçide çizildiği için zamana bağlı olmalı.
