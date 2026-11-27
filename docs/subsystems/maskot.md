---
title: Maskot Prizma
type: subsystem
created: 2026-11-22
updated: 2026-11-24
sources:
  - code: fabrika/engine.html
  - code: fabrika/render_scenes.py
  - code: fabrika/video.py
  - code: assets/prizma_referans.png
verified_at: 3bb9cb3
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
