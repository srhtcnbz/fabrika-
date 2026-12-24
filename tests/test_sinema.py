from fabrika import standartlar as S, kalite_kontrol as K, main as M, ideas, spec as SP


def _spec(brand):
    return {"brand_id": brand, "scenes": [{"type": "hook", "dur": 3, "lines": ["Ay neden", "*uzaklaşıyor?*"], "say": "Ay neden uzaklaşıyor?"},
                                          {"type": "illus", "dur": 7.5, "prompt": "ocean waves at night on rocks"},
                                          {"type": "outro", "dur": 3, "text": "Son."}]}


def test_cinema_allows_longer_shots_and_quiet_rhythm():
    assert S.sinema(_spec("tema_belgesel")) and not S.sinema(_spec("hat_atolyesi"))
    ids = lambda sp: [b["id"] for b in S.kontrol_spec(sp) if b["durum"] == "basarisiz"]
    assert "cekim_suresi" not in ids(_spec("tema_belgesel"))
    assert "cekim_suresi" in ids(_spec("hat_atolyesi"))
    k = S.kinetik({"ritim": "sinema"})
    assert k["zoom"] == 0 and k["flas"] == 0 and k["sarsinti_px"] == 0 and k["sfx_vurus"] == 0 and k["sfx_whoosh"] == 0
    assert S.ritim_sec("sinema", None) != "sinema"          # senarist sinema ritmini kendisi seçemez; markadan gelir


def test_gate_downgrades_motion_rules_in_cinema(monkeypatch, tmp_path):
    f = tmp_path / "v.mp4"; f.write_bytes(b"x")
    monkeypatch.setattr(K, "probe", lambda p: dict(duration=30.0, width=1080, height=1920, fps=30.0, vcodec="h264", acodec="aac", has_audio=False))
    monkeypatch.setattr(K, "motion", lambda p: [(t / 10, 0.2) for t in range(300)])      # sakin gerçek çekim
    monkeypatch.setattr(K, "cuts", lambda p: [5.0, 10.0, 15.0, 20.0, 25.0])
    monkeypatch.setattr(K, "first_last_mae", lambda p, d: None)
    bad = lambda r: {x["id"] for x in r["sonuclar"] if x["durum"] == "basarisiz"}
    assert "kamera_hareketi" in bad(K.olc(str(f), _spec("hat_atolyesi")))
    assert not bad(K.olc(str(f), _spec("tema_belgesel"))) & K.HAREKET_KURALLARI
    assert "cekim_suresi" in K.HAREKET_KURALLARI


def test_belgesel_slots():
    ch = {"belgesel": {"enabled": True, "slots": [1, 3]}}
    assert [M.belgesel_due(ch, n) for n in range(5)] == [False, True, False, True, False]
    assert not M.belgesel_due(ch, 1, haber={"url": "x"}) and not M.belgesel_due(ch, 1, fragman={"id": 1})
    assert not M.belgesel_due({}, 1)
    assert all(M.belgesel_due({"belgesel": {"enabled": True, "slots": "all"}}, n) for n in range(6))
    idea = {"spec": {"scenes": []}}
    M._belgesel(idea, True)
    assert idea["spec"]["voice_style"] == "belgesel" and idea["belgesel"]


def test_cinema_note_only_when_on():
    ideas.CINEMA[0] = False
    assert ideas._cinema_note() == ""
    ideas.CINEMA[0] = True
    assert '"stock"' in ideas._cinema_note()
    ideas.CINEMA[0] = False


def test_critique_keeps_stock_frames_and_voice(monkeypatch):
    sp = SP.validate({"brand_id": "tema_belgesel", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["Ay neden", "*uzaklaşıyor?*"], "prompt": "a full moon rising over the ocean", "stock": "full moon ocean",
         "frames": ["./_photos/v_1/0001.jpg"], "fps_v": 30, "bg_src": "./_photos/v_1/0001.jpg"},
        {"type": "illus", "dur": 4, "prompt": "ocean waves crashing on rocks", "stock": "ocean waves rocks", "frames": ["./_photos/v_2/0001.jpg"], "fps_v": 30},
        {"type": "outro", "dur": 3, "text": "Son."}]})
    sp["voice_style"] = "belgesel"
    sent = {}
    def ask(prompt, image=None):
        sent["p"] = prompt
        return ('{"ok": false, "score": 6, "weak": ["x"], "fixes": ["y"], "scenes": ['
                '{"type":"hook","dur":3,"lines":["Ay neden","*uzaklaşıyor?*"],"prompt":"a full moon rising over the ocean","stock":"full moon ocean"},'
                '{"type":"illus","dur":4,"prompt":"a museum fossil seashell","stock":"fossil shell museum"},'
                '{"type":"outro","dur":3,"text":"Son."}]}')
    monkeypatch.setattr(ideas, "_ask", ask)
    fixed, _ = ideas.critique(sp, "x.jpg")
    assert '"frames"' not in sent["p"]                                # kare listeleri denetçiye gitmez
    assert fixed["voice_style"] == "belgesel"
    assert fixed["scenes"][0]["frames"] == ["./_photos/v_1/0001.jpg"] and fixed["scenes"][0]["bg_src"].endswith("0001.jpg")
    assert "frames" not in fixed["scenes"][1]                          # sorgusu değişti: yeniden aranacak


def test_cinema_music_has_no_transition_swoosh_and_keeps_mood():
    import numpy as np, wave
    from fabrika import music
    sp = SP.validate({"brand_id": "tema_belgesel", "muzik": "dogu", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["Ay neden", "*uzaklaşıyor?*"], "prompt": "a full moon rising over the ocean"},
        {"type": "illus", "dur": 4, "prompt": "ocean waves crashing on rocks", "gecmis": True},
        {"type": "outro", "dur": 3, "text": "Son."}]})
    sp["ritim"] = "sinema"
    assert sp["muzik"] == "dogu" and sp["scenes"][1]["gecmis"] is True
    assert music.make_sfx(sp) is None
    w = wave.open(music.make(sp, "x"))
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32767
    assert len(x) > 9 * 44100 and np.abs(x).max() > 0.3
    assert SP.validate({"brand_id": "tema_belgesel", "muzik": "rock", "scenes": sp["scenes"]}).get("muzik") is None


def test_tema_belgesel_has_cinema_grade_and_engine_supports_it():
    import json, pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    brand = json.loads((root / "brands" / "tema_belgesel.json").read_text(encoding="utf-8"))
    assert brand["theme"]["post"]["grade"] == "cinema"
    eng = (root / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert "p.grade === 'cinema'" in eng
    assert "(TH().post || {}).grade === 'cinema'" in eng
    assert "p.grade === 'silver' && (f * 7919) % 23 === 0" in eng


def test_real_cinema_music_assets_loop_and_fallback(monkeypatch):
    import os, numpy as np
    from fabrika import music
    for mood in music.DIZILER:
        assert music._music_asset(mood) is not None
    assert os.path.isfile(os.path.join(music.ASSETS_MUSIC, "LISANS.txt"))
    sp = {"brand_id": "tema_belgesel", "muzik": "antik", "scenes": [{"type": "illus", "dur": 70.0}]}
    monkeypatch.delenv("FABRIKA_REAL_MUSIC", raising=False)
    real = music.make_cinema(sp, "uzun-belgesel")
    assert len(real) == int(70.5 * music.SR) and np.abs(real).max() > 0.5
    monkeypatch.setenv("FABRIKA_REAL_MUSIC", "0")
    synth = music.make_cinema({"brand_id": "tema_belgesel", "muzik": "antik", "scenes": [{"type": "illus", "dur": 5.0}]}, "sentez")
    assert len(synth) == int(5.5 * music.SR) and np.abs(synth).max() > 0.5


def test_bilgi_lower_third_and_rehook_note():
    import pathlib
    sp = SP.validate({"brand_id": "tema_belgesel", "scenes": [
        {"type": "hook", "dur": 3, "lines": ["Ay neden", "*uzaklaşıyor?*"], "prompt": "moon over ocean"},
        {"type": "illus", "dur": 5, "prompt": "deep ocean ridge", "bilgi": "65.000 km · Atlas Okyanusu"},
        {"type": "outro", "dur": 3, "text": "Son."}]})
    assert sp["scenes"][1]["bilgi"] == "65.000 km · Atlas Okyanusu"
    eng = (pathlib.Path(__file__).resolve().parent.parent / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert "function cineFact(" in eng and "cineFact(sc.bilgi" in eng
    ideas.CINEMA[0] = True
    try:
        note = ideas._cinema_note()
        assert "BİLGİ KARTI" in note and "RE-HOOK" in note
    finally:
        ideas.CINEMA[0] = False


def test_ai_clip_fallback_budget_and_rollback(monkeypatch):
    from fabrika import video, stock
    monkeypatch.setattr(video, "FAL_KEY", "k")
    monkeypatch.setattr(video, "FAL_MODEL", "fal-ai/test-video")
    monkeypatch.delenv("FABRIKA_AI_CLIP", raising=False)
    monkeypatch.delenv("FABRIKA_AI_CLIP_MAX", raising=False)
    calls = []
    monkeypatch.setattr(video, "_provider_generate", lambda prompt, sec, aspect, out: calls.append((prompt, sec, aspect)))
    monkeypatch.setattr(stock, "extract_frames_from_file", lambda src, key, need, start=0.0, max_dur=None: [f"./_photos/v_{key}/0001.jpg"] * 60)
    sp = {"scenes": [
        {"type": "illus", "dur": 5, "stock": "already ok", "prompt": "skip me", "frames": ["./_photos/v_ok/0001.jpg"]},
        {"type": "illus", "dur": 5, "stock": "ocean crust", "prompt": "molten basalt forming new ocean crust"},
        {"type": "illus", "dur": 5, "stock": "tectonic plates", "prompt": "second unmatched scene"},
    ]}
    assert video.ai_clip_fallback(sp) == 1
    assert len(calls) == 1 and sp["scenes"][1]["ai_clip"] is True and len(sp["scenes"][1]["frames"]) == 60
    assert "frames" not in sp["scenes"][2]                    # bütçe sınırı (varsayılan 1) korundu

    monkeypatch.setenv("FABRIKA_AI_CLIP", "0")
    assert video.ai_clip_fallback(sp) == 0


def test_cinema_critic_no_mascot_and_top_scrim(monkeypatch):
    import pathlib
    eng = (pathlib.Path(__file__).resolve().parent.parent / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert "if (S.mascot === false || CINE()) return;" in eng
    assert "ctx.createLinearGradient(0, 0, 0, H * .28)" in eng
    assert "let sz = 46; ctx.font = disp(sz)" in eng and "ctx.fillText(t, 540, BAR + 90, 940)" in eng
    assert "if (sc.caption && !dup) cineTag(" in eng

    seen = []
    monkeypatch.setattr(ideas, "_ask", lambda prompt, image=None: seen.append(prompt) or '{"ok": true, "score": 9, "weak": []}')
    ideas.critique(_spec("tema_belgesel"), "x.jpg")
    ideas.critique(_spec("hat_atolyesi"), "x.jpg")
    assert "sinema belgeseli" in seen[0] and "3D yok" in seen[0]
    assert "mühendislik videosunun görsel denetçisisin" in seen[1]


def test_stock_excludes_rejected_video_and_bilgi_counts_as_rehook(monkeypatch):
    from fabrika import stock
    vids = [
        {"id": 111, "duration": 10, "video_files": [{"file_type": "video/mp4", "width": 1080, "height": 1920, "link": "https://x/1.mp4"}]},
        {"id": 222, "duration": 10, "video_files": [{"file_type": "video/mp4", "width": 1080, "height": 1920, "link": "https://x/2.mp4"}]},
    ]
    c = stock.candidates(vids, 4, exclude={"111"})
    assert [v["id"] for v, _ in c] == [222]

    sp = SP.validate({"brand_id": "tema_belgesel", "scenes": [
        {"type": "hook", "dur": 4, "lines": ["Bu ne?"], "say": "Bu ne?", "prompt": "ocean aerial view"},
        {"type": "illus", "dur": 6, "say": "Suyun altında dev bir akıntı var.", "prompt": "underwater current"},
        {"type": "illus", "dur": 5, "say": "Buzul suları dibe çöker.", "bilgi": "3.500 m · Danimarka Boğazı", "prompt": "arctic sea"},
        {"type": "illus", "dur": 4, "say": "Böylece okyanuslar nefes alır.", "prompt": "deep ocean"},
        {"type": "outro", "dur": 3, "text": "Son.", "say": "Son."},
    ]})
    bulgular = S.kontrol_spec(sp)
    assert not any(b["id"] == "merak_dongusu" for b in bulgular)
    sp["scenes"][2].pop("bilgi")
    assert any(b["id"] == "merak_dongusu" for b in S.kontrol_spec(sp))






def test_sinema_parlaklik_ayari():
    """25 Ara: marka dosyasındaki vinyet değişikliği ilk birleştirmede unutulmuştu; renk ayarı iki dosyada birlikte durur."""
    import json, pathlib
    kok = pathlib.Path(__file__).resolve().parent.parent
    post = json.loads((kok / "brands" / "tema_belgesel.json").read_text(encoding="utf-8"))["theme"]["post"]
    eng = (kok / "fabrika" / "engine.html").read_text(encoding="utf-8")
    assert post["vignette"] <= .35 and "saturate(1.08) brightness(1.06)" in eng and "saturate(.88) brightness(.97)" not in eng
