"""Fragman A/B: uzun video üretmeden önce ~1 dk'lık dikey fragmanlarla konu x tarz ölçümü (29 Kas, Serhat).
channels.yaml 'fragman': {per_day, max_sec, min_age_h, adaylar: [{id, konu, tarz}]}.
Her aday bir kez üretilir; 48 saat dolunca izlenme yüzdesi + geçilmeyen oranıyla sıralanır, kazananın uzun videosu yapılır."""

TARZLAR = {
    "belgesel": "SİNEMATİK BELGESEL: sakin, derin ve ciddi anlatım; gerçekçi 3D/fotoğraf ağırlıklı karanlık atmosfer, yavaş kamera, "
                "her sahnede tek güçlü görüntü; cümleler kısa ama ağırbaşlı",
    "merak": "HIZLI MERAK: enerjik, tempolu anlatım; sık sahne değişimi, sayılar ve karşılaştırmalar, her 5-6 sn'de yeni bir 'ama' / soru",
}


def pick(ch, queue, today):
    """Sıradaki fragman adayı (henüz üretilmemiş ilk aday) ya da None. Günlük sınır: per_day."""
    cfg = ch.get("fragman") or {}
    if not cfg.get("adaylar") or cfg.get("enabled") is False:
        return None
    mine = [i for i in queue if i.get("channel") == ch["id"] and i.get("fragman")]
    if sum(1 for i in mine if i.get("day") == today) >= cfg.get("per_day", 1):
        return None
    done = {i["fragman"] for i in mine}
    return next((a for a in cfg["adaylar"] if a["id"] not in done), None)


def prompt(a, max_sec):
    return (f"\nBU VİDEO BİR FRAGMAN (uzun belgesel videonun dikey tanıtımı). KONU SABİT: {a['konu']}\n"
            f"TARZ: {TARZLAR.get(a.get('tarz'), a.get('tarz', ''))}.\n"
            f"Süre: {max_sec - 8}-{max_sec} sn, 8-11 sahne. Yapı: 0-2 sn'de konunun en çarpıcı sorusu; ortada en etkileyici 3-4 an/bilgi "
            "(hepsini anlatma, iştah aç); son sahnede asıl cevabı VERME, merakı açık bırakan tek bir soruyla bitir. "
            "'Yakında', 'tam video', 'devamı' gibi söz verme; abone/takip çağrısı yok. Bu konuyu daha önce yapılmış olsa da işle.\n")


def score(p):
    """Karşılaştırma puanı: izlenme yüzdesi ağırlıklı, geçilmeyen oranı ve günlük izlenme destekli."""
    return (p.get("avg_pct") or 0) + 0.5 * (p.get("engaged_pct") or 0) + min(20, (p.get("per_day") or 0) / 50)


def report(ch, perf):
    """Telegram raporu için satırlar: aday başına sonuç, hepsi min_age_h dolunca kazanan."""
    cfg = ch.get("fragman") or {}
    if not cfg.get("adaylar"):
        return []
    by = {p["fragman"]: p for p in perf.values() if p.get("fragman")}
    min_age = cfg.get("min_age_h", 48)
    lines = ["\n🎬 Fragman A/B (uzun video adayları):"]
    for a in cfg["adaylar"]:
        p = by.get(a["id"])
        if not p:
            lines.append(f"• {a['id']} {a['konu'][:30]} / {a.get('tarz')}: henüz yayında değil")
            continue
        lines.append(f"• {a['id']} {a['konu'][:30]} / {a.get('tarz')}: {p['views']} izl., "
                     + (f"%{p['avg_pct']} izlendi" if p.get("avg_pct") else "oran yok")
                     + (f", geçilmeyen %{p['engaged_pct']}" if p.get("engaged_pct") else "")
                     + ("" if p.get("age_h", 0) >= min_age else f" ({p.get('age_h', 0)} sa, {min_age} sa bekleniyor)"))
    ready = [(a, by[a["id"]]) for a in cfg["adaylar"] if a["id"] in by and by[a["id"]].get("age_h", 0) >= min_age]
    if len(ready) == len(cfg["adaylar"]):
        a, p = max(ready, key=lambda x: score(x[1]))
        lines.append(f"🏆 Kazanan: {a['id']} ({a['konu']} / {a.get('tarz')}). Uzun versiyonu bu konu ve tarzla üretilecek.")
    return lines
