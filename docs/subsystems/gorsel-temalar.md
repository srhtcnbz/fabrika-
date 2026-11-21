---
title: Görsel temalar (her gün farklı görünüm)
type: subsystem
created: 2026-11-21
updated: 2026-11-21
sources:
  - code: channels.yaml
  - code: brands/tema_poster.json
  - code: brands/tema_radar.json
  - code: brands/tema_holo.json
  - code: brands/tema_arsiv.json
  - code: brands/hat_atolyesi.json
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/ideas.py
  - code: assets/fonts/LISANS.txt
verified_at: 0cf50f4
---

# Görsel temalar

Videolar birbirinin kopyası gibi görünmesin diye her gün sıradaki tema kullanılır: `channels.yaml` `themes`
listesi, `fabrika/ideas.py` `theme_of` (tarih sırası; `FABRIKA_THEME` ortam değişkeni zorlar). Tema bir `brands/*.json`
dosyasıdır: renkler, yazı tipleri, `desc` (Claude'a anlatılan görünüm) ve `theme` bayrakları.

| Tema | Görünüm |
|---|---|
| `hat_atolyesi` | teknik çizim (blueprint), lacivert ızgara |
| `tema_poster` | düz poster bilim anlatımı, gece mavisi, toon gölgeleme |
| `tema_radar` | karanlık belgesel, soğuk ışık, sahne başında tarayan ışık |
| `tema_holo` | hologram arayüzü, tel kafes nesneler, köşe parantezleri, tarama çizgileri |
| `tema_arsiv` | eski arşiv filmi, gümüş siyah-beyaz, gren, titreşim, serif yazı |

`theme` bayrakları: `bg` (grid/flat/black/holo, `engine.html` `themedBg`), `post` (grade, grain, flicker, vignette, scan, sweep;
`post`), `d3` (`mat`: std/toon/wire, `bloom`, `cold`; `engine3d.js` `stylize`).

Stiller Lemo-Opuscar'daki stillerin görsel dilinden (fikir düzeyinde) esinlenildi; oradaki STYLE.md metinleri (CC BY-NC) kopyalanmadı.
Yazı tipleri Poppins ve Lora, OFL 1.1 (`assets/fonts/LISANS.txt`).

> ⚠️ Canvas'ı filtreyle kendi üstüne çizmek güvenilir değil; gümüş ton ayarı önce geçici bir tuvale kopyalayıp geri çizer (`post`).

> ⚠️ Hologram temasında bloom yüksek olursa dokulu gezegenler beyaz lekeye döner; `tema_holo` bloom 0,5.
