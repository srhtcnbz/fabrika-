"""Teknoloji radarı (her gün): Claude internette araştırır, Fabrika'yı (kanal büyütme amacıyla) ileri taşıyabilecek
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
- GitHub Actions (public repo: dakika sınırsız), günde 5 Shorts, 20-30 sn, video başına ~15-20 dk render.
- Görsel: belgesel modunda Pexels stok video; uymazsa Cloudflare Workers AI FLUX.2 klein (günlük ücretsiz kota ~10.000 neuron) -> Pollinations
  (anahtarsız, 45 sn'de 1); gerçek fotoğraf Wikimedia Commons, uzayda NASA arşivi. 3D anlatıcı: CC0 RobotExpressive (GLTF). Öz denetim: Claude kareleri puanlar (şu an 5-6/10).
- Senaryo: Claude (abonelik, claude CLI); Claude düşerse Gemini metin modeli. Görüntü: Playwright Chromium içinde kendi motorumuz; three.js r170 (yazılımsal WebGL),
  prosedürel + NASA dokulu gezegenler, HDRI ışık, 5 görsel tema, kelime kelime altyazı.
- Ses: Gemini TTS (gemini-3.1-flash-tts-preview, ücretsiz katman, 5 ses dönüşümlü), yedek edge-tts; altyazı zamanlaması faster-whisper.
- Analiz: YouTube Data + Analytics API, günlük Telegram raporu, en iyi/kötü videolar senaryo istemine giriyor.
KISITLAR: ücretsiz olmalı (kart isteyen servis yok), GitHub runner'da GPU yok, lisans ticari kullanıma uygun olmalı (MIT/Apache/CC0/OFL).

DÜN ÖNERİLENLER (tekrar etme, yalnızca yeni bir gelişme varsa an):
{dun}

GÖREV: Web'de araştır (SON 48 SAAT öncelikli; yoksa son 2 hafta) ve Fabrika'ya GERÇEKTEN faydası olabilecek en fazla 5 yenilik bul.
Her gün özellikle şunu tara: ücretsiz (kartsız) görsel/video/3D model/TTS API'leri ve kotaları (Cloudflare, Pollinations, Hugging Face,
Together, Google, yeni açık modeller), çalışır durumda mı, sınırları değişti mi. Ücretli/kart isteyen servisleri ÖNERME.
1) Kodla video/animasyon/3D üretiminde yeni ücretsiz araçlar, kütüphaneler, teknikler (ör. three.js sürümleri, HyperFrames, Remotion, Motion Canvas, shader/efekt kütüphaneleri)
2) Daha iyi/ücretsiz Türkçe seslendirme veya müzik/ses efekti üretimi (yeni Gemini TTS modelleri, açık kaynak modeller)
3) YouTube Shorts algoritması, para kazanma ve "özgün olmayan içerik" kurallarındaki değişiklikler
4) Türkiye'de şu sıralar ilgi gören bilim/uzay/doğa/tarih konuları (video fikri olarak 3-5 somut başlık)
Uydurma; her maddeye kaynak bağlantısı koy. Emin olmadığın şeyi yazma.

ÇIKTI: Yalnızca Telegram'a gidecek Türkçe düz metin rapor (en fazla 3.500 karakter, markdown tablo yok). Her madde için:
"• Ne: ... | Fayda: ... | Zorluk: kolay/orta/zor | Kaynak: <link>". En sona "ÖNERİM:" satırıyla bugün uygulanmaya en değer tek şeyi yaz. Gerçekten yeni ve faydalı bir şey yoksa "Bugün kayda değer yenilik yok." yaz, doldurma.
EN SONA, raporun dışında, 4. başlıktaki gündem konularını önümüzdeki 2 haftayı da kapsayacak şekilde (5-10 konu; gök olayları,
yıl dönümleri, uzay görevleri, gündemdeki bilim haberleri) şu satırla makine okunur olarak ekle; tarihleri web'den doğrula:
GUNDEM_JSON: [{{"konu": "kısa konu", "tarih": "YYYY-AA-GG", "not": "doğrulanmış kısa bilgi + kaynak"}}]"""


def _claude(prompt):
    """claude CLI ile web araştırması: (metin, hata). Metin 200 karakterden kısaysa hata sayılır."""
    from . import claude_creds
    claude_creds.apply_env()
    cmd = ["claude", "-p", prompt, "--output-format", "text", "--max-turns", "40", "--allowedTools", "WebSearch,WebFetch"]
    if os.environ.get("FABRIKA_MODEL"):
        cmd += ["--model", os.environ["FABRIKA_MODEL"]]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    except Exception as e:
        return "", f"{type(e).__name__}"
    text = (r.stdout or "").strip()
    if r.returncode != 0 or len(text) < 200:
        return "", (r.stderr or text or f"çıkış kodu {r.returncode}").strip()
    return text, ""


DRY = os.environ.get("FABRIKA_RADAR_DRY", "").strip() in ("1", "true", "yes")


def _say(text):
    """Deneme koşusunda (FABRIKA_RADAR_DRY=1) Telegram'a gitmez, depoya yazılmaz; yalnız günlük."""
    if DRY:
        print("[deneme] Telegram'a gidecekti:", text[:3000])
    else:
        notify.info(text)


def run():
    today = dt.date.today().isoformat()
    try:
        dun = "\n".join((storage.load_meta().get("radar_son") or [])[-12:]) or "(yok)"
    except Exception:
        dun = "(yok)"
    prompt = PROMPT.format(today=today, dun=dun)
    text, err = _claude(prompt)
    if not text:
        from . import llm_gemini                               # 12 Ara: Claude anahtarı iptal edilince radar hiç çalışmadı
        if llm_gemini.available():
            print(f"radar: Claude olmadı ({err[:120]}), Gemini (Google arama) deneniyor")
            try:
                text = llm_gemini.ask(prompt, web=True).strip()
                err = "" if len(text) >= 200 else f"Gemini kısa yanıt ({len(text)} karakter)"
            except Exception as e:
                text, err = "", f"{err[:100]} | {str(e)[:100]}"
    if not text or err:
        print("radar hata:", err[:400])
        _say(f"⚠️ Teknoloji radarı bugün çalışmadı ({err[:200]})")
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
    if DRY:
        _say(text)
        return
    meta = storage.load_meta()
    meta["radar"] = {"date": today, "text": text[:6000]}
    meta["radar_son"] = ((meta.get("radar_son") or []) + [l.strip()[:160] for l in text.splitlines() if l.strip().startswith("•")])[-30:]
    if gundem:
        meta["gundem"] = gundem
    storage.save_meta(meta)
    if "kayda değer yenilik yok" in text.lower() and not gundem:
        print("radar: yenilik yok, Telegram'a gönderilmedi")
        return
    head = f"🛰 Günlük teknoloji radarı ({today})\nBeğendiğini Claude'a söyle, uygulasın.\n\n"
    if gundem:
        text += "\n\n🗓 Video gündemine eklenen konular:\n" + "\n".join(f"- {g.get('tarih', '?')}: {g['konu']}" for g in gundem)
    body = head + text
    for i in range(0, len(body), 3800):                  # Telegram mesaj sınırı ~4096
        notify.info(body[i:i + 3800])


if __name__ == "__main__":
    run()
