---
title: Viral kalite standartları ve otomatik kalite kontrol
type: subsystem
created: 2026-11-27
updated: 2026-11-27
sources:
  - code: fabrika/standartlar.py
  - code: fabrika/kalite_kontrol.py
  - code: fabrika/engine3d.js
  - code: fabrika/engine.html
  - code: fabrika/music.py
  - code: fabrika/video.py
verified_at: 76c3cdf
---

# Viral kalite standartları

13 viral Short'un ölçümünden (viral-kare-analiz-2026-11-27) çıkan eşikler `fabrika/standartlar.py` içinde TEK yerde durur;
motor, ses karışımı, spec denetimi ve kalite kontrol hep oradan okur. Eşikler küçük örnekten türetildi, gerçek izlenme
verisiyle yeniden kalibre edilmeli.

| Alan | Eşik (zorunlu = başarısız, tavsiye = uyarı) | Nerede uygulanır |
|---|---|---|
| Biçim/süre | 1080x1920, >=30 fps, H.264+AAC; 22-40 sn hedef, <=59 | `render_spec`, `spec.SHORTS_MAX_SEC` |
| Kanca (0-2 sn) | ilk sn YDIF>=8, ilk 3 sn>=10; kanca metni <=0.5 sn'de; ses <=0.3 sn | `engine3d.js` (kamera ease-out, ilk karede hareket), `sHook` ilk satır t=0 |
| Ritim | ortalama çekim 2-5 sn, 8-12 sahne; sabit çekim <=6 sn | `ideas.py` DSL, `kontrol_spec`, kalite kontrol |
| Görsel | rim ışık, gölge (2048), renk/kontrast/vinyet geçişi, yavaş yaklaşma (%14) | `engine3d.js` `GRADE`, `environment` |
| Altyazı | ekranda 2-4 kelime, konuşulan kelime vurgulu, dikey %72.5 (`CAP_Y=1392`) | `engine.html` `chunks`, `wordCaps` |
| Ses | -12 ±2.5 LUFS, TP<=-1 dBTP, LRA<=6; sessizlik <=0.5 sn; >=1.5 olay/sn; kesimlerde SFX | `music.mix/normalize/make_sfx` |
| Bitiş | kesik bitiş (fade-out yok), son 0.3 sn RMS>=-30 dB; `spec["loop"]="gorsel"` ile son 0.6 sn ilk kareye geçer | `music.make`, `engine.html` `draw` |

## Kalite kapısı
`video._kalite_kapisi` her render sonrası `kalite_kontrol.olc` çalıştırır. `channels.yaml` `video.quality_gate`: `warn` (varsayılan:
günlüğe yazar, `idea["kalite"]`'ya özetler) | `fail` (zorunlu ihlalde hata) | `off`. Ölçüm hatası üretimi durdurmaz.

El ile: `python -m fabrika.kalite_kontrol video.mp4 [--spec spec.json] [--json rapor.json]` (çıkış 0 geçti, 1 başarısız, 2 ölçüm hatası).

> ⚠️ Bazı eşikler viral örneklerin kendisinde de tutmuyor (ör. NYK videosunda 8 sn pencerelerinde 1.5x hareket tepesi yok, true peak 0.4 dBTP).
> Tavsiye seviyesindekiler yalnızca uyarıdır; zorunlular ilk aylarda `warn` modunda izlenmeli.

> ⚠️ Altyazı/ilk metin süreleri videodan değil spec zamanlamasından denetlenir (`--spec`); video üstünde yalnızca ses/görüntü ölçülür.

## Kinetik katman ve ses darbesi (örnek render doğrulaması)
- `standartlar.KINETIK`: sahne başından itibaren her 0.5 sn'de ortak darbe ızgarası. `engine.html kinetik()` punch-zoom + sürekli yumuşak salınım uygular (60 ms atak: kesim sanılmaz); videonun ~%72'sinde yoğunluk zirvesi (`doruk`).
- Sarsıntı (`sarsinti_px`) ve flaş (`flas`, `sahne_basi_flas`) 2026-11-27'de KAPATILDI (değerler 0; yeniden açmak için standartlar.KINETIK).
- `music.make_sfx` aynı ızgarada boom/tık vurur; efektler sesin 15 dB altında kalır ve sesi bastırmaz. `ses_vurus` artık tavsiye.
- `music._loudnorm_2pass`: ön sıkıştırma/limiter + iki geçişli doğrusal loudnorm + son limiter. Darbeli karışımda limiter ~2 LU düşürdüğü için `norm_I=-10.5` (ölçülen ≈ -14, hedef -12±2.5). Hazır m4a mux'ta yeniden AAC'lenmez (TP şişmesi).
- Müzikte son akor sönmez (fade-out yok): bitişte sessizlik yok.
- Not: ses_vurus (1.53/sn) ve LUFS (-14.2) sınıra yakın; yeni TTS sesi/spec ile yeniden ölçülmeli.

> ⚠️ `ses_vurus` zorunluyken karışım efektle sesi "pompalıyordu": konuşma arka planın ~13 dB altına düştü (izleyici: "seslendirme arkada kalmış"). Bir ölçü kuralını tutturmak için konuşmayı asla bastırma; asıl metrik `ses_farki_db` (konuşma − arka plan, hedef ≥ 12 dB).
