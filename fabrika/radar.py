"""Teknoloji radarı (haftalık): Claude internette araştırır, Fabrika'yı (kanal büyütme amacıyla) ileri taşıyabilecek
yenilikleri Telegram'a kısa bir rapor olarak gönderir. Hiçbir şeyi kendisi değiştirmez; uygulama kanal sahibinin onayıyla yapılır.
Kullanım: python -m fabrika.radar"""
import datetime as dt
import os
import subprocess
from . import notify, storage

PROMPT = """Sen "Fabrika" adlı otomatik YouTube Shorts kanalının teknoloji araştırmacısısın. Bugün {today}.
AMAÇ: Türkçe bilim/uzay/okyanus/tarih "bunu biliyor muydun?" kanalını büyütmek ve YouTube Partner Programı eşiğine
(abone + nitelikli Shorts izlenmesi; 1 Şubat 2027'den itibaren yeni başvurularda 20 milyon / 90 gün) ulaştırmak.

FABRİKA ŞU AN NE KULLANIYOR:
- GitHub Actions (ücretsiz özel repo kotası ~2.000 dk/ay), günde 1 video, video başına ~20 dk.
- Senaryo: Claude (abonelik, claude CLI). Görüntü: Playwright Chromium içinde kendi motorumuz; three.js r170 (yazılımsal WebGL),
  prosedürel + NASA dokulu gezegenler, HDRI ışık, 5 görsel tema, kelime kelime altyazı.
- Ses: Gemini TTS (gemini-3.1-flash-tts-preview, ücretsiz katman, 5 ses dönüşümlü), yedek edge-tts; altyazı zamanlaması faster-whisper.
- Analiz: YouTube Data + Analytics API, günlük Telegram raporu, en iyi/kötü videolar senaryo istemine giriyor.
KISITLAR: ücretsiz olmalı (kart isteyen servis yok), GitHub runner'da GPU yok, lisans ticari kullanıma uygun olmalı (MIT/Apache/CC0/OFL).

GÖREV: Web'de araştır (son 1-2 hafta öncelikli) ve şu başlıklarda Fabrika'ya GERÇEKTEN faydası olabilecek en fazla 6 yenilik bul:
1) Kodla video/animasyon/3D üretiminde yeni ücretsiz araçlar, kütüphaneler, teknikler (ör. three.js sürümleri, HyperFrames, Remotion, Motion Canvas, shader/efekt kütüphaneleri)
2) Daha iyi/ücretsiz Türkçe seslendirme veya müzik/ses efekti üretimi (yeni Gemini TTS modelleri, açık kaynak modeller)
3) YouTube Shorts algoritması, para kazanma ve "özgün olmayan içerik" kurallarındaki değişiklikler
4) Türkiye'de şu sıralar ilgi gören bilim/uzay/doğa/tarih konuları (video fikri olarak 3-5 somut başlık)
Uydurma; her maddeye kaynak bağlantısı koy. Emin olmadığın şeyi yazma.

ÇIKTI: Yalnızca Telegram'a gidecek Türkçe düz metin rapor (en fazla 3.500 karakter, markdown tablo yok). Her madde için:
"• Ne: ... | Fayda: ... | Zorluk: kolay/orta/zor | Kaynak: <link>". En sona "ÖNERİM:" satırıyla bu hafta uygulanmaya en değer tek şeyi yaz.
EN SONA, raporun dışında, 4. başlıktaki gündem konularını önümüzdeki 2 haftayı da kapsayacak şekilde (5-10 konu; gök olayları,
yıl dönümleri, uzay görevleri, gündemdeki bilim haberleri) şu satırla makine okunur olarak ekle; tarihleri web'den doğrula:
GUNDEM_JSON: [{{"konu": "kısa konu", "tarih": "YYYY-AA-GG", "not": "doğrulanmış kısa bilgi + kaynak"}}]"""


def run():
    today = dt.date.today().isoformat()
    cmd = ["claude", "-p", PROMPT.format(today=today), "--output-format", "text", "--max-turns", "40",
           "--allowedTools", "WebSearch,WebFetch"]
    if os.environ.get("FABRIKA_MODEL"):
        cmd += ["--model", os.environ["FABRIKA_MODEL"]]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    text = (r.stdout or "").strip()
    if r.returncode != 0 or len(text) < 200:
        notify.info(f"⚠️ Teknoloji radarı bu hafta çalışmadı ({(r.stderr or text)[:200]})")
        return
    import json, re
    gundem = []
    m = re.search(r"GUNDEM_JSON:\s*(\[.*\])", text, re.S)
    if m:
        try:
            gundem = [g for g in json.loads(m.group(1)) if isinstance(g, dict) and g.get("konu")][:12]
        except Exception as e:
            print("gündem okunamadı:", type(e).__name__)
        text = text[:m.start()].strip()
    meta = storage.load_meta()
    meta["radar"] = {"date": today, "text": text[:6000]}
    if gundem:
        meta["gundem"] = gundem
    storage.save_meta(meta)
    head = f"🛰 Haftalık teknoloji radarı ({today})\nBeğendiğini Claude'a söyle, uygulasın.\n\n"
    if gundem:
        text += "\n\n🗓 Video gündemine eklenen konular:\n" + "\n".join(f"- {g.get('tarih', '?')}: {g['konu']}" for g in gundem)
    body = head + text
    for i in range(0, len(body), 3800):                  # Telegram mesaj sınırı ~4096
        notify.info(body[i:i + 3800])


if __name__ == "__main__":
    run()
