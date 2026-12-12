"""Claude yedeği: Gemini metin modeli (GEMINI_API_KEY, seslendirmede zaten kullanılan anahtar; ücretsiz katman).

11 Ara: CLAUDE_CODE_OAUTH_TOKEN iptal edildi ('OAuth token revoked'). Sonuç: stok çekim seçimi ilk Pexels adayına düştü
(konuyla ilgisiz görüntü) ve fikir üretimi hep başarısız olup 10 sn'lik görselsiz yedek şablon üretildi. Claude çağrısı
başarısız olunca aynı istek (görsel ve web araması dahil) Gemini'ye gider. Kapatmak: FABRIKA_LLM_GEMINI=0."""
import base64, mimetypes, os, time

DEFAULT_MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]   # 12 Ara: gemini-2.5-flash 404; pro ücretsiz katmanda kapalı (429)
AUTH_MARKERS = ("failed to authenticate", "oauth token", "token revoked", "invalid api key", "not logged in",
                "authentication_error", "invalid_grant", "401")


def enabled():
    return os.environ.get("FABRIKA_LLM_GEMINI", "1").strip().lower() not in ("0", "false", "no", "off")


def available():
    return enabled() and bool(os.environ.get("GEMINI_API_KEY", "").strip())


def is_auth_error(msg):
    """Claude'un oturum/anahtar hatası mı: öyleyse bu çalışmada Claude bir daha denenmez (her çağrı ~6 sn kaybettiriyordu)."""
    m = str(msg or "").lower()
    return any(k in m for k in AUTH_MARKERS)


def models(env_value=None):
    """FABRIKA_GEMINI_TEXT_MODEL (virgülle, öne eklenir) + varsayılanlar; tekrarlar elenir."""
    env_value = os.environ.get("FABRIKA_GEMINI_TEXT_MODEL", "") if env_value is None else env_value
    out = []
    for m in [x.strip() for x in env_value.split(",")] + DEFAULT_MODELS:
        if m and m not in out:
            out.append(m)
    return out


def body(prompt, image=None, web=False):
    """generateContent istek gövdesi. image: dosya yolu (kontak sayfası/aday ızgarası) satır içi eklenir."""
    text = prompt
    parts = []
    if image:
        with open(image, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        mime = mimetypes.guess_type(str(image))[0] or "image/jpeg"
        parts.append({"inline_data": {"mime_type": mime, "data": data}})
        text = f"(Bahsedilen görsel dosyası ({image}) bu mesaja ekli; dosyayı okumana gerek yok, ekteki görsele bak.)\n\n{prompt}"
    parts.append({"text": text})
    b = {"contents": [{"role": "user", "parts": parts}],
         "generationConfig": {"temperature": 0.9, "maxOutputTokens": 16384}}
    if web:
        b["tools"] = [{"google_search": {}}]
    return b


def text_of(js):
    """Yanıttan düz metin (düşünce parçaları hariç). Boşsa ValueError."""
    cands = js.get("candidates") or []
    if not cands:
        raise ValueError(f"boş yanıt: {str(js.get('promptFeedback') or js)[:160]}")
    parts = (cands[0].get("content") or {}).get("parts") or []
    out = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not out.strip():
        raise ValueError(f"metin yok (finishReason={cands[0].get('finishReason')})")
    return out


def ask(prompt, image=None, web=False, post=None, sleep=time.sleep):
    """Claude'un `_ask` sözleşmesi: metin döndürür, olmazsa RuntimeError. Geçici hatada (429/5xx) bir tur daha denenir."""
    if post is None:
        import requests
        post = requests.post
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Gemini: GEMINI_API_KEY yok")
    b, errs = body(prompt, image, web), []
    for rnd in range(2):
        transient = False
        for m in models():
            try:
                r = post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                         headers={"x-goog-api-key": key}, json=b, timeout=300 if web else 180)
                if r.status_code != 200:
                    import re as _re
                    quota = ", ".join(sorted(set(_re.findall(r'"quotaId": "([^"]+)"', r.text) + _re.findall(r'"quotaValue": "([^"]+)"', r.text))))
                    errs.append(f"{m}: HTTP {r.status_code} " + (f"kota: {quota}" if quota else ' '.join(r.text.split())[:160]))
                    transient = transient or r.status_code == 429 or 500 <= r.status_code < 600
                    continue
                out = text_of(r.json())
                print(f"LLM: Gemini {m}" + (" (görselli)" if image else "") + (" (web)" if web else ""))
                return out
            except Exception as e:
                errs.append(f"{m}: {type(e).__name__} {str(e)[:160]}")
        if not transient or rnd == 1:
            break
        sleep(15)
    print("Gemini hataları:", " || ".join(errs)[:1500])
    raise RuntimeError(f"Gemini metin olmadı ({errs[-1] if errs else '?'})")
