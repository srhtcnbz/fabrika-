"""Gemini TTS model zinciri ve yeniden deneme kararları (saf mantık, ağ yok)."""

DEFAULT_MODELS = ["gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]


def model_chain(env_value="", defaults=None):
    """FABRIKA_TTS_MODEL (virgülle ayrılmış, öne eklenir) + varsayılanlar; boşluk atılır, tekrarlar elenir (sıra korunur)."""
    out = []
    for m in [x.strip() for x in (env_value or "").split(",")] + list(DEFAULT_MODELS if defaults is None else defaults):
        if m and m not in out:
            out.append(m)
    return out


def is_transient(status):
    """Kota (429) ve sunucu hataları (5xx) beklenince düzelebilir; 400/403/404 düzelmez."""
    return status == 429 or (isinstance(status, int) and 500 <= status < 600)


def retry_rounds(env_value, default=1):
    """FABRIKA_TTS_RETRY: tüm modeller geçici hata verince kaç tur daha denensin (0 = eski davranış). Geçersiz değer -> varsayılan."""
    try:
        return max(0, min(3, int(str(env_value).strip())))
    except (TypeError, ValueError):
        return default
