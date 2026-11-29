"""Seslendirme öncesi ek metin normalleştirme (saf mantık, ağ yok).

tts.clean içindeki mevcut birim kurallarının kaçırdığı yazımları okunur hale getirir: km/h, °F, m/s², binlik noktası
(1.000.000), para simgeleri, bilimsel gösterim (5,97×10²⁴), GB/MHz, mph, AU. FABRIKA_TTS_CLEAN=0 ile kapatılır (eski davranış)."""
import os, re

_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_UNIT_WORDS = [
    (r"(\d)\s*km/h\b", r"\1 kilometre bölü saat"),
    (r"(\d)\s*mph\b", r"\1 mil bölü saat"),
    (r"(\d)\s*m/s²", r"\1 metre bölü saniye kare"),
    (r"(\d)\s*°\s*F\b", r"\1 derece Fahrenheit"),
    (r"(\d)\s*GHz\b", r"\1 gigahertz"), (r"(\d)\s*MHz\b", r"\1 megahertz"), (r"(\d)\s*kHz\b", r"\1 kilohertz"),
    (r"(\d)\s*TB\b", r"\1 terabayt"), (r"(\d)\s*GB\b", r"\1 gigabayt"), (r"(\d)\s*MB\b", r"\1 megabayt"),
    (r"(\d)\s*AU\b", r"\1 astronomik birim"),
    # 2026-11-29: yoğunluk, güç, frekans, kısa süre/uzunluk birimleri (eskiden harf harf ya da "kilogram/m³" okunuyordu)
    (r"(\d)\s*kg/m³", r"\1 kilogram bölü metreküp"), (r"(\d)\s*g/cm³", r"\1 gram bölü santimetreküp"),
    (r"(\d)\s*kWh\b", r"\1 kilovatsaat"), (r"(\d)\s*GW\b", r"\1 gigavat"), (r"(\d)\s*MW\b", r"\1 megavat"),
    (r"(\d)\s*kW\b", r"\1 kilovat"), (r"(\d)\s*W\b", r"\1 vat"), (r"(\d)\s*Hz\b", r"\1 hertz"),
    (r"(\d)\s*[µμ]m\b", r"\1 mikrometre"), (r"(\d)\s*nm\b", r"\1 nanometre"), (r"(\d)\s*ms\b", r"\1 milisaniye"),
]
_CHEM = [(r"CO₂|\bCO2\b", "karbondioksit"), (r"H₂O|\bH2O\b", "su"), (r"\bO₂\b", "oksijen"), (r"\bN₂\b", "azot"), (r"CH₄", "metan")]
_NEG = re.compile(r"(?<![\w.,])[-−](?=\d)")               # " -270" -> "eksi 270" (aralık "5-10" ve "1969-1972" etkilenmez)
_TIMES_BY = re.compile(r"(\d)\s*×(?=\s*\d)")
_TIMES_FOLD = re.compile(r"(\d)\s*(?:×|x(?![\w]))")      # "5×", "10x hızlı" -> "5 kat"
_MONEY = [(r"\$\s*(\d[\d.,]*)", r"\1 dolar"), (r"(\d[\d.,]*)\s*\$", r"\1 dolar"),
          (r"€\s*(\d[\d.,]*)", r"\1 avro"), (r"(\d[\d.,]*)\s*€", r"\1 avro"),
          (r"£\s*(\d[\d.,]*)", r"\1 sterlin"), (r"(\d[\d.,]*)\s*£", r"\1 sterlin")]
_THOUSANDS = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?![\d]|[.,]\d)")
_SCI = re.compile(r"(\d(?:,\d+)?)\s*[×x]\s*10([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)")


def enabled(env_value=None):
    v = os.environ.get("FABRIKA_TTS_CLEAN", "1") if env_value is None else env_value
    return str(v).strip().lower() not in ("0", "false", "hayır", "hayir", "off")


def _sci(m):
    exp = m.group(2).translate(_SUP)
    neg = exp.startswith("-")
    return f"{m.group(1)} çarpı 10 üzeri {'eksi ' if neg else ''}{exp.lstrip('-')}"


def normalize(text, on=None):
    """Mevcut kurallardan ÖNCE uygulanır. Kapalıysa metne dokunmaz."""
    t = str(text)
    if not enabled(on):
        return t
    t = _SCI.sub(_sci, t)
    t = _TIMES_BY.sub(r"\1 çarpı ", t)
    t = _TIMES_FOLD.sub(r"\1 kat", t)
    t = _NEG.sub("eksi ", t)
    t = re.sub(r"[~≈]\s*(?=\d)", "yaklaşık ", t)
    t = re.sub(r"\s&\s", " ve ", t)
    for a, b in _CHEM:
        t = re.sub(a, b, t)
    for a, b in _UNIT_WORDS:
        t = re.sub(a, b, t)
    t = _THOUSANDS.sub(lambda m: m.group(1).replace(".", ""), t)
    for a, b in _MONEY:
        t = re.sub(a, b, t)
    return t
