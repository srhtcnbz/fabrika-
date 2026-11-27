---
title: Haftalık teknoloji radarı
type: operation
created: 2026-11-21
updated: 2026-11-27
sources:
  - code: fabrika/radar.py
  - code: .github/workflows/radar.yml
verified_at: b1998a6
---

# Haftalık teknoloji radarı

`radar` iş akışı her pazar (~09:17 TR) ve elle çalışır. `fabrika/radar.py`, Claude CLI'yi `WebSearch`/`WebFetch` araçlarıyla çalıştırır;
Fabrika'nın şu anki yapısını ve kısıtlarını (ücretsiz, GPU'suz, ticari lisans) bilerek yeni araçları, ses modellerini, YouTube kural
değişikliklerini ve gündemdeki konuları araştırır. Rapor Telegram'a gider ve `meta["radar"]`'a yazılır. Hiçbir şeyi kendisi uygulamaz. Raporun sonundaki `GUNDEM_JSON` satırı ayrıştırılıp `meta["gundem"]`'e yazılır (tarihli gündem konuları).

> ⚠️ Radar web kaynaklarını özetler ve yanılabilir: ilk raporda YPP için "abone şartı kalkıyor" dedi; başka kaynaklar
> 1.000 abone şartının sürdüğünü söylüyor. Uygulamadan önce birincil kaynağı (YouTube'un kendi sayfası) kontrol et.

> ⚠️ Kaç dakika sürdüğüne bak: 40 tur sınırı ve 30 dk zaman aşımı var; uzun araştırma kotayı yer.

> ⚠️ İlk raporda süper Ay "24 Kasım" yazıyordu; ikinci turda NASA'ya göre 24 Aralık çıktı. Gündem tarihleri yanlış olabilir,
> bu yüzden her senaryo ayrıca web'de doğrulanır ([[kanal-analizi]] değil, `fabrika/ideas.py` `fact_check`).
