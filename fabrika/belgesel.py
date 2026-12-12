"""Türkçe kısa belgeseller: ortak senaryo ve ses yönetimi."""
import os
import re


def enabled():
    return os.getenv("FABRIKA_BELGESEL_ANLATI", "").strip().lower() not in {"0", "false", "off", "no"}


def active(spec):
    return (enabled() and spec.get("voice_style") == "belgesel"
            and spec.get("lang", "tr") == "tr")


STORY = """Türkçe kısa sinema belgeseli yaz. Kendi başına ilginç, doğrulanabilir TEK bir ayrıntı seç.
Konu insan, doğa, bilim veya kültür olabilir. Konuyu stok bolluğu değil hikâye belirlesin.
İlk planda somut bir nesne veya eylem göster. İlk cümle 4-8 kelimelik gerçek bir soru olsun.
Örneğin bir nakıştaki iki çiçek önce tek tek anlam kazanır, birlikteyse açılıştaki soruyu yanıtlar.
Bu örneği kopyalama. Kendi konunda iki kısa ipucu ver. Ortada izleyicinin varsayımını değiştiren
ikinci bir soru veya somut keşif olsun. Finalde ilk görüntüye dön, cevabı açıkça ver.
İzleyici ilk kareyi artık farklı okumalı. Liste, dolgu, bağıran başlık, klişe ve takip çağrısı yok.
Her sahnenin say alanında yalnızca seslendirilecek doğal Türkçe olsun; yönetmen notu, etiket ve ünlem yok.
Toplam 42-48 kelime, 28-32 saniye. Her cümleyi sesli okur gibi kontrol et. Özel adları doğru yaz.
visual_anchor alanına İngilizce tek bir devamlılık tarifi yaz (en fazla 180 karakter):
dönem, coğrafya, ışık yönü, renkler, yinelenen eşya ve giysi ayrıntıları. Bu tarif bütün planlarda
kullanılacak; kadraja her defasında aynı kişileri sokma. Her prompt'ta ana öğeyi merkezdeki %70'te tut.
Detaydan mekâna açıl, insan ölçeğine dön, keşifte yakın plan kullan. Final ilk plandaki motifi genişten göstersin.
Geçmişin canlandırmasında stock kullanma. Zamana özgü olmayan doğa çekiminde bile konum ve ışık uyuşmalı.
Temsili görüntüyü arşiv kaydı gibi sunma. Tarih, sayı ve iddiaları uydurma, claims alanında ayrı ayrı belirt.
Başlık cevabı ele vermesin. Sadece JSON döndür:
{"title":"en fazla 55 karakter","visual_anchor":"English continuity notes","series":"kanal serisi","caption":"kısa açıklama","hashtags":["#..."],
"muzik":"dogu veya antik veya bati veya doga veya modern","ritim":"sakin","points":["özet"],"claims":["iddia"],
"scenes":[{"type":"hook","lines":["kısa soru"],"say":"...","dur":4,"prompt":"English cinematic shot description"},
{"type":"illus","say":"...","dur":5,"prompt":"English cinematic shot description","caption":["kısa başlık"]},
{"type":"outro","text":"cevap","say":"...","dur":4,"prompt":"English cinematic shot description"}]}
Şemadaki illus sahnesini 3-5 ayrı plana genişlet. hook.lines: 1-4 satır, satır başına en fazla 18 karakter.
Her planda İngilizce prompt zorunlu, stock yalnızca gerçekten uygun görüntü bulunabilirse eklenir."""


def prepare_visuals(spec):
    """Denetimden sonra da aynı kamera rotasını ve dönem kurallarını uygula."""
    if not spec.get("story_locked"):
        return
    routes = ("push", "track", "rise", "push", "drift", "rise")
    for i, scene in enumerate(spec["scenes"]):
        scene["cine_path"] = "reveal" if scene["type"] == "outro" else routes[i % len(routes)]
        if scene.get("gecmis") and not scene.get("frames"):
            scene.pop("stock", None)


def visual_prompt(spec, scene):
    text = scene.get("prompt", "")
    if not spec.get("story_locked"):
        return text
    anchor = spec.get("visual_anchor") or "natural low-key contrast, soft directional light, muted colors"
    return f"{text}. Continuity where visible: {anchor}. Keep key detail inside central 70%."

DELIVERY = ("Türkçe sinema belgeseli. Tek bir dinleyiciye anlatır gibi sıcak, derin ve doğal konuş. "
            "İlk soruyu içten bir merakla sor, ardından kısa bir nefes bırak. İpuçlarını akıcı anlat. "
            "Ortadaki keşifte anahtar sözcüğü hafifçe vurgula. Son cevaptan önce kısa bir es ver, "
            "finali yumuşak ama duyulur bir sesle bitir. Reklam tonu, fısıltı ve yapay uzun duraklama yok.")


def issue(scenes, strict=True):
    if not 5 <= len(scenes) <= 7 or [s["type"] for s in scenes] != ["hook"] + ["illus"] * (len(scenes)-2) + ["outro"]:
        return "Bir hook, 3-5 illus ve bir outro kullan."
    lines = [s.get("say", "").strip() for s in scenes]
    if not all(lines) or not all(s.get("prompt") for s in scenes):
        return "Her sahneye anlatım (say) ve görsel tarifi (prompt) ekle."
    if not lines[0].endswith("?") or not 4 <= len(lines[0].split()) <= 8:
        return "Açılışta 4-8 kelimelik tek bir soru sor."
    if re.search(r"biliyor mu(?:ydun|sun)(?:uz)?\b", lines[0], re.I):
        return "Genel bir giriş yerine doğrudan nesne veya eylemi sor."
    if any(re.search(r"\[.*?\]|!", line) for line in lines):
        return "Seslendirme metninden yönetmen etiketlerini ve ünlemleri çıkar."
    if lines[-1].endswith("?") or len(set(lines)) != len(lines):
        return "Tekrarları çıkar, kapanışta soruyu yanıtla."
    count = sum(len(line.split()) for line in lines)
    # Son düzeltmede küçük sapma yüzünden iyi bir anlatımı kaybetme.
    if not (42 <= count <= 48 if strict else 39 <= count <= 51):
        return f"Anlatım {count} kelime. Anlamı koruyarak 42-48 kelimeye getir."
    duration = sum(s["dur"] for s in scenes)
    if not (28 <= duration <= 32 if strict else 26 <= duration <= 34):
        return "Plan sürelerinin toplamı 28-32 saniye olsun."
