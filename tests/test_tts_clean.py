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
