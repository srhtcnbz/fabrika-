# Work log

Append-only. Newest entries at the bottom.

---

## [2026-11-16] setup | docs/ wiki scaffolded

- Categories: concepts - architecture - subsystems - decisions - reference - operations - history
- Baseline commit: `0acfe06`
- Created: `docs/{CLAUDE,index,log}.md`, `raw/`, 4 `.claude/commands/docs-*`,
  and `.claude/scripts/docs-lint.py`

- Grow modunda başlatıldı. İlk sayfa: `architecture/calisma-akisi` (koddan yazıldı:
  iş akışı, `fabrika/main.py`, `fabrika/notify.py`, `channels.yaml`).

## [2026-11-20] fix | YouTube token, Claude CLI kurulumu, yedek şablon

- `calisma-akisi` sayfasına 4 tuzak eklendi (yedek şablon, npm allow-scripts, OAuth Testing modu, Telegram komut gecikmesi).
- [2026-11-20] Kalite puanı döngüsü ve preview adımı eklendi; yedek şablonun asıl nedeni: 'Durdur' notu.
- [2026-11-20] Gerçek 3D motor (three.js) eklendi; sayfa: `subsystems/3d-motor`.
- [2026-11-21] Seslendirme tek parça + kelime zamanlı kesime geçti; sayfa: `subsystems/seslendirme`.
- [2026-11-21] Gerçek dokular, HDRI, kelime altyazısı, 3D kanca (dal: gercekcilik).
- [2026-11-21] Görsel temalar eklendi; sayfa: `subsystems/gorsel-temalar`.
- [2026-11-21] Kanal analizi ve günlük rapor eklendi; sayfa: `subsystems/kanal-analizi`.
- [2026-11-21] Haftalık teknoloji radarı eklendi; sayfa: `operations/teknoloji-radari`.
- [2026-11-22] Kanal serileri ve Grokbot uyumu; sayfa: `subsystems/kanal-yapisi`.
- [2026-11-22] Actions dakikası: `fabrika.yml` hafif `poll` (review+publish+preflight) ve ağır `generate` olarak bölündü; yedek cron TR 13:30/20:30; `preflight` komutu, Playwright/whisper önbelleği, `phase` süre günlükleri, isteğe bağlı `video.fps` (varsayılan 30), `tests/test_preflight.py`. README zamanlayıcı: 30 dk, 13-20; cron-job.org'u Serhat panelden değiştirmeli. Sayfa: `architecture/calisma-akisi`.


