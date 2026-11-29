from fabrika.tts_clean import normalize
from fabrika import tts


def test_units():
    assert normalize("120 km/h") == "120 kilometre bölü saat"
    assert normalize("25 °F") == "25 derece Fahrenheit"
    assert normalize("9,8 m/s²") == "9,8 metre bölü saniye kare"
    assert normalize("3 GB ve 5 GHz") == "3 gigabayt ve 5 gigahertz"
    assert normalize("5 AU") == "5 astronomik birim"


def test_thousands_and_money():
    assert normalize("1.000.000 kişi") == "1000000 kişi"
    assert normalize("384.400 km") == "384400 km"
    assert normalize("3.5 km") == "3.5 km"            # ondalık nokta bozulmaz
    assert normalize("5 $ ve €20") == "5 dolar ve 20 avro"


def test_scientific():
    assert normalize("5,97×10²⁴ kg") == "5,97 çarpı 10 üzeri 24 kg"
    assert normalize("1×10⁻³") == "1 çarpı 10 üzeri eksi 3"


def test_off_switch(monkeypatch):
    monkeypatch.setenv("FABRIKA_TTS_CLEAN", "0")
    assert normalize("120 km/h") == "120 km/h"


def test_clean_pipeline():
    c = tts.clean("Hız 120 km/h, nüfus 1.000.000, ağırlık 5,97×10²⁴ kg")
    assert "kilometre bölü saat" in c and "1000000" in c and "çarpı 10 üzeri 24" in c and "5 virgül 97" in c
    assert tts.clean("12 km/sa") == "12 kilometre hızla."   # eski kurallar korunur


def test_negative_chem_times_2026_11_29():
    assert normalize("Sıcaklık -270 °C") == "Sıcaklık eksi 270 °C"
    assert normalize("1969-1972 arası, 2-3 kat") == "1969-1972 arası, 2-3 kat"      # aralık bozulmaz
    assert normalize("CO₂ ve H2O") == "karbondioksit ve su"
    assert normalize("10x hızlı, 5×") == "10 kat hızlı, 5 kat"
    assert normalize("2×3") == "2 çarpı 3"
    assert normalize("~50 km, A & B") == "yaklaşık 50 km, A ve B"
    assert normalize("60 Hz, 8 W, 5 µm, 10 kg/m³") == "60 hertz, 8 vat, 5 mikrometre, 10 kilogram bölü metreküp"
    assert normalize("5,97×10²⁴ kg") == "5,97 çarpı 10 üzeri 24 kg"                   # bilimsel gösterim önceliği korunur


def test_disabled_keeps_old_text_2026_11_29():
    s = "-270 °C, CO₂, 10x, ~5"
    assert normalize(s, on="0") == s
