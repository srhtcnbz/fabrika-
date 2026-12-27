"""Türkçe kısa belgeseller: ortak senaryo ve ses yönetimi."""
import os
import re


def enabled():
    return os.getenv("FABRIKA_BELGESEL_ANLATI", "").strip().lower() not in {"0", "false", "off", "no"}


def active(spec):
    return (enabled() and spec.get("voice_style") == "belgesel"
            and spec.get("lang", "tr") == "tr")


STORY = """Türkçe kısa sinema belgeseli yaz. Kendi başına ilginç, doğrulanabilir TEK bir ayrıntı seç.
Konu insan, doğa, bilim veya kültür olabilir.
İlk üç saniye için üç kısa soru düşün, yalnız en güçlü olanı yaz. 4-6 kelime hedefle.
İlk iki kelimede somut nesneyi veya eylemi adlandır. Örneğin "Ahtapotun üç kalbi neden var?"
İlk karenin prompt alanında aynı nesneyi olayın sonucu görünür hâlde, yakın ve parlak ışıkta göster. Genel manzarayla başlama.
Ekran yazısı soruyu kısaltsın. Finalde görüntüyle açıklayabileceğin, doğrulanabilir bir soru seç.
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
Her planda İngilizce prompt zorunlu."""


def min_stock():
    """22 Ara (Serhat: "Şimdi 4-6 çekime geç"): Türkçe belgeselde en az kaç plan gerçek çekim (stock) taşısın.
    FABRIKA_MIN_STOCK=0 eski hikâye modu: stok yalnız gerçekten uygunsa, denetçi uyumsuz stoğu prompt'a çevirir."""
    try:
        return max(0, int(os.getenv("FABRIKA_MIN_STOCK", "4")))
    except ValueError:
        return 4


def stock_rule():
    n = min_stock()
    if not n:
        return ("Konuyu stok bolluğu değil hikâye belirlesin. "
                "stock yalnızca gerçekten uygun görüntü bulunabilirse eklenir.")
    return (f"GERÇEK ÇEKİM: planların en az {n}'üne, tercihen 5-6'sına \"stock\" ekle (aramada genelde 1-2'si bulunamaz): Pexels'te dikey bulunabilecek gerçek hareketli bir çekimi "
            "anlatan 2-4 somut İngilizce kelime (nesne, doğa, insan, mekân). Konuyu, gerçek çekimle gösterilebilecek planları olan bir hikâyeden seç. "
            "Yalnız geçmişin canlandırması ve hiç çekilemeyen anlar (yerin içi, atom, uzay olayı) stock'suz kalsın.")


def stock_count(scenes):
    return sum(1 for s in scenes if s.get("stock"))


def critic_stock_note():
    n = min_stock()
    if not n:
        return " Uyumsuz stok yerine ortak tarife uygun prompt ver."
    return (f" Uyumsuz stoğu önce daha somut 2-4 İngilizce kelimelik bir stock sorgusuyla değiştir; en az {n} planda stock kalsın."
            " Yalnız hiç çekilemeyen planı prompt'a çevir.")


def keep_stock(new_scenes, old_scenes):
    """Denetçi gerçek çekimi en az sayının altına indirdiyse, sildiği stok sorgularını (geçmiş sahne hariç) sırayla geri koyar."""
    n = min_stock()
    restored = 0
    for new, old in zip(new_scenes, old_scenes):
        if stock_count(new_scenes) >= n:
            break
        if old.get("stock") and not new.get("stock") and not old.get("gecmis"):
            new["stock"] = old["stock"]
            restored += 1
    return restored


def keep_footage(spec, prev):
    """24 Ara: denetçi stok sorgusunu daraltınca uygun çekim bulunamıyor, eldeki gerçek çekim atılıp yapay görsele dönülüyordu
    (4 çekimle başlayan video 2/6 yayınlandı). keep_stock yalnız SORGUYU sayar; bu, bulunan GÖRÜNTÜYÜ sayar: en az sayının altındaysa
    önceki turun çekimini geri koyar. Önce denetçinin hâlâ gerçek çekim istediği (stock'u duran) sahneler. Dönen: geri konan sayı."""
    new, old = spec.get("scenes") or [], (prev or {}).get("scenes") or []
    if len(new) != len(old):
        return 0
    n, used = min_stock(), {str(s.get("_stock_id")) for s in new if s.get("frames") and s.get("_stock_id")}
    lost = [(a, b) for a, b in zip(new, old)
            if b.get("frames") and b.get("_stock_id") and not a.get("frames") and (not a.get("gecmis") or b.get("gecmis")) and a.get("type") == b.get("type")
            and a.get("say") == b.get("say")]
    lost.sort(key=lambda ab: not ab[0].get("stock"))
    back = 0
    for a, b in lost:
        if sum(1 for s in new if s.get("frames")) >= n:
            break
        if str(b["_stock_id"]) in used:
            continue
        for k in ("frames", "fps_v", "_stock_id", "_credit", "stock"):
            if b.get(k) is not None:
                a[k] = b[k]
        a["src" if a["type"] == "illus" else "bg_src"] = b["frames"][0]
        used.add(str(b["_stock_id"]))
        back += 1
    return back


def prepare_visuals(spec):
    """Denetimden sonra da aynı kamera rotasını ve dönem kurallarını uygula."""
    if not spec.get("story_locked"):
        return
    routes = ("push", "track", "rise", "push", "drift", "rise")
    for i, scene in enumerate(spec["scenes"]):
        scene["cine_path"] = "reveal" if scene["type"] == "outro" else routes[i % len(routes)]
        if scene.get("gecmis") and not scene.get("frames") and not str(scene.get("stock", "")).startswith(("pexels:", "pixabay:")):   # ikizde seçilmiş çekim kalır
            scene.pop("stock", None)


def opening_mode(ch, n, cin):
    """Belgesel videonun açılışı: 'hizli' / 'sakin'. Kanalda `acilis` sabit bir kol veriyorsa hep o (27 Ara: Türkçe kanal 'hizli');
    yoksa acilis_test açıkken videolar sırayla iki kola düşer (19 Ara A/B; n = kanalın kuyruktaki video sayısı). Belgesel değilse None."""
    if not cin:
        return None
    if ch.get("acilis") in ("hizli", "sakin"):
        return ch["acilis"]
    if not ch.get("acilis_test"):
        return None
    return "hizli" if n % 2 == 0 else "sakin"


def apply_opening(spec, mode):
    """Render'dan hemen önce çağrılır (öz denetim spec'i yeniden kurduğu için daha erken yazılan alan kaybolur).
    'hizli': motor ilk çekimi ilk 0,7 sn'de yakından açar (engine.html cineOpen). Yalnız sinema markasında."""
    from . import standartlar
    scenes = (spec or {}).get("scenes") or []
    for sc in scenes:
        sc.pop("acilis", None)
    if mode == "hizli" and scenes and standartlar.sinema(spec):
        scenes[0]["acilis"] = "hizli"
        return True
    return False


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
    if strict and len(lines[0].split()) > 6:
        return "Açılışı 4-6 kelimelik tek soruya indir. Çıkardığın ayrıntıyı ikinci sahneye taşı."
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
    if strict and stock_count(scenes) < min_stock():
        return (f"Gerçek çekim az: {stock_count(scenes)} planda stock var. En az {min_stock()} plana 2-4 İngilizce kelimelik "
                "gerçek çekim sorgusu (stock) ekle; gerekirse aynı soruyu gerçek çekimle gösterilebilecek planlarla anlat.")
    duration = sum(s["dur"] for s in scenes)
    if not (28 <= duration <= 32 if strict else 26 <= duration <= 34):
        return "Plan sürelerinin toplamı 28-32 saniye olsun."


def opening_note(spec):
    """Sahne içi kelime zamanları bazı ses motorlarında tahminidir."""
    if not active(spec) or not spec.get("scenes"):
        return ""
    first = spec["scenes"][0]
    words = first.get("words")
    if first.get("type") != "hook" or not words:
        return ""
    try:
        end = float(words[-1][1])
    except (TypeError, IndexError, KeyError, ValueError):
        return ""
    if not 0 < end <= 120:
        return ""
    label = "3 sn içinde" if end <= 3 else "3 sn aşıldı"
    return f"Açılış tahmini: {end:.3f} sn ({label})"
