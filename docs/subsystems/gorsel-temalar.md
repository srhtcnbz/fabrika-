---
title: Görsel temalar (her gün farklı görünüm)
type: subsystem
created: 2026-11-21
updated: 2026-11-24
sources:
  - code: channels.yaml
  - code: brands/tema_poster.json
  - code: brands/tema_radar.json
  - code: brands/tema_holo.json
  - code: brands/tema_arsiv.json
  - code: brands/hat_atolyesi.json
  - code: fabrika/look.py
  - code: fabrika/engine.html
  - code: fabrika/engine3d.js
  - code: fabrika/ideas.py
  - code: assets/fonts/LISANS.txt
verified_at: 76c3cdf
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

## Görünüm anahtarı: `look` (realistic / classic)

Temadan bağımsız ikinci eksen. `realistic` (varsayılan): sıcak ana ışık + soğuk dolgu/kenar ışığı, ışık yönüne düşen yumuşak zemin gölgesi,
taş/toprak/metal dokuları, önbellekli yumuşak arka plan + paralaks, Ken Burns yakınlaşması, kartlarda gölge/gradyan, `post` içinde
ton ayarı + vinyet + ince gren. `classic`: eski blueprint çizimi (temanın kendi `post` ayarı dahil). Çözümleme sırası ve kod:
`fabrika/look.py` (`FABRIKA_LOOK` ortam değişkeni > `spec.look` > `brand.theme.look` > `realistic`); motor `engine.html` içinde `LOOK`/`RL()`
ile dallanır, `render_scenes.py` değeri `full["look"]` olarak taşır. Tema `post` bayrakları (gümüş ton, gren, vinyet) varsa gerçekçi ton ayarı
bunların üstüne tekrar uygulanmaz. Yalnızca kodla çizilir; ücretli API/anahtar yok. Gerçek 3D (three.js) sahneler değişmedi.

> ⚠️ `draw(t)` yalnız `t`'ye bağlı kalmalı; gerçekçi önbellekler (arka plan, gren, doku deseni) tohumlu ve t'den bağımsız üretilir.

> ⚠️ Süre bütçesi: GPU'suz Chromium'da `shadowBlur`, desen dolgusu ve `overlay`/`soft-light` karışımları pahalı. Örnek spec (737 kare) ~272 sn idi; ağır efekt eklerken kareyi ekran görüntüsüyle ölç (`getImageData` ölçümü yanıltır, tuval yazılıma düşer).

Fotoğraflı arka plan/kart ve altyazı bandı: [[gorseller]] (`look` derecelendirmesi fotoğraflara da uygulanır; classic'te de aynı altyazı bandı geçerli).
