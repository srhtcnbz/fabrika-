---
title: Maskot Prizma
type: subsystem
created: 2026-11-22
updated: 2026-11-22
sources:
  - code: fabrika/engine.html
  - code: fabrika/render_scenes.py
  - code: fabrika/video.py
  - code: assets/prizma_referans.png
verified_at: 96cf1bd
---

# Maskot Prizma

Kanalın simgesi olan kristalden türetilmiş, gözlü, meraklı karakter. Kodla çizilir (`fabrika/engine.html` `mascot`), her sahnenin
üstüne, sol üstte (≈150, 440) küçük olarak biner; Shorts'un kapalı alanlarına (alt %25, sağ %15) girmez.

- İfade (`mood`): kanca → şaşkın sonra meraklı; "!" içeren/fact sahnesi → şaşkın; "?" içeren → düşünceli (baloncuklar); outro → mutlu.
- Ağız gerçekten konuşmayla senkron: `render_scenes.mouth_envelope` seslendirmenin (müzikten ÖNCE) kare başına ses düzeyini çıkarır,
  `spec["mouth"]` ile motora gider (`fabrika/video.py`).
- Göz kırpma, süzülme, hafif sallanma zamanın fonksiyonu (deterministik). `channels.yaml` `video.mascot: false` kapatır.
- Grokbot'un aynı karakteri kullanması için referans: `assets/prizma_referans.png`.

> ⚠️ Ağız zarfı birleşik ses (müzik+ses) üzerinden alınırsa müzikte de konuşuyor gibi açılır; zarf yalnızca seslendirmeden alınmalı.

> ⚠️ Prizma bize ait özgün bir tasarım; bilinen bir karaktere benzetilmemeli.
