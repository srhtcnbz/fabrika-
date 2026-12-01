from fabrika import standartlar as S

def test_no_profile_is_old_behaviour():
    k = S.kinetik({})
    for key, v in S.KINETIK.items():
        assert k[key] == v

def test_profiles_differ_and_are_deterministic():
    a = S.kinetik({"ritim": "sakin", "seed": "Ay"})
    b = S.kinetik({"ritim": "enerjik", "seed": "Ay"})
    assert a == S.kinetik({"ritim": "sakin", "seed": "Ay"})
    assert a["aralik_s"] > b["aralik_s"] and a["zoom"] < b["zoom"] and a["sfx_vurus"] == 0
    assert S.kinetik({"ritim": "sakin", "seed": "Mars"}) != a          # aynı profil, farklı video -> farklı sayılar
    assert S.kinetik({"ritim": "gerilim", "seed": "x"})["doruk_konum"] == 0.8

def test_ritim_sec():
    assert S.ritim_sec("gerilim", "Uzayın Sırları") == "gerilim"
    assert S.ritim_sec("saçma", "Uzayın Sırları") == "sakin"
    assert S.ritim_sec(None, None) == "dengeli"

def test_motor_ayarlari_camera_follows_profile():
    m = S.motor_ayarlari({"ritim": "sakin", "seed": "x"})
    assert m["gorsel"]["kamera_it"] < S.GORSEL["kamera_it"] and m["kinetik"]["gecis_s"] > 0.4
