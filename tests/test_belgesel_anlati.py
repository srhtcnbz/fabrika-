import json
import fabrika
import pytest
from fabrika import belgesel, ideas, tts, video


@pytest.fixture
def doc(monkeypatch):
    monkeypatch.delenv("FABRIKA_BELGESEL_ANLATI", raising=False)
    monkeypatch.setattr(ideas, "CINEMA", [True])
    monkeypatch.setattr(ideas, "LAST_FORMAT", [None])
    monkeypatch.setattr(ideas, "LAST_SCORE", None)
    monkeypatch.setattr(tts, "MOOD", [None])
    lines = ["Bir ağacın yaşını nasıl okursunuz?",
             "Kesilmiş gövdeye yakından bakınca iç içe halkalar görürsünüz.",
             "İlkbaharda büyüyen açık renkli dokuyu daha koyu bir şerit izler.",
             "Peki bu iki renk kaç yılı anlatır?",
             "Birlikte tek bir yılı gösterirler.",
             "İşte ağacın yaşını bu çiftleri sayarak tahmin edersiniz."]
    scenes = [dict(type="illus", say=line, dur=5, prompt="tree rings macro closeup") for line in lines]
    scenes[0].update(type="hook", lines=["Ağacın yaşı?"])
    scenes[-1].update(type="outro", text="Bir yıl")
    return dict(title="Ağacın yaşı", scenes=scenes, muzik="doga")


def test_rewrite_and_review(doc, monkeypatch):
    prompts = []
    def ask(prompt, **kwargs):
        prompts.append(prompt)
        data = json.loads(json.dumps(doc))
        if len(prompts) != 2:
            data["scenes"][0]["say"] = "Bir ağaç."
        return json.dumps(data)
    monkeypatch.setattr(ideas, "_ask", ask)
    idea = ideas._blueprint_idea(dict(brand="tema_belgesel", fact_check=False), [])
    assert belgesel.STORY in prompts[0] and "Açılışta 4-8" in prompts[1]
    spec = idea["spec"]
    assert not idea["fallback"] and spec["muzik"] == "doga" and spec["story_locked"]
    fixed, _ = ideas.critique(spec, "sheet.jpg")
    assert fixed["scenes"][0]["say"] == doc["scenes"][0]["say"]


def test_scope(doc, monkeypatch):
    assert ideas._story_mode({}) and not ideas._story_mode({"language": "en"})
    for key in ("HABER", "FRAGMAN"):
        with monkeypatch.context() as m:
            m.setattr(ideas, key, [True])
            assert not ideas._story_mode({})
    monkeypatch.setenv("FABRIKA_BELGESEL_ANLATI", "0")
    assert not ideas._story_mode({}) and not belgesel.active({"voice_style": "belgesel"})


def test_voice(doc, monkeypatch):
    doc["voice_style"] = "belgesel"
    monkeypatch.setattr(tts, "GEMINI_KEY", "test")
    calls = []
    monkeypatch.setattr(tts, "_gemini", lambda text, path, voice: calls.append((text, voice)))
    monkeypatch.setattr(tts, "_duration", lambda path: 30)
    monkeypatch.setattr(tts, "_silences", lambda path: [])
    monkeypatch.setattr(tts, "_whisper_words", lambda path: [])
    monkeypatch.setattr(tts, "_cuts_from_silence", lambda *args: [])
    monkeypatch.setattr(tts, "_assemble", lambda *args: "audio")
    assert tts.synth(doc) == "audio"
    text, voice = calls[0]
    assert voice == "Charon" and text.count("\n\n") == 5
    part = tts._body("gemini-3.8", text, voice)["contents"][0]["parts"][0]
    assert part["text"] == text and part["speech_metadata"]["style"] == belgesel.DELIVERY
    assert belgesel.DELIVERY in tts._body("gemini-2.5", text, voice)["contents"][0]["parts"][0]["text"]


def test_no_silent_documentary(doc, monkeypatch):
    monkeypatch.setattr(fabrika, "render_scenes", object(), raising=False)
    doc["voice_style"] = "belgesel"
    for fn in ("_illus_step", "_photos_step"):
        monkeypatch.setattr(video, fn, lambda *args: None)
    monkeypatch.setattr(tts, "synth", lambda *args: None)
    with pytest.raises(video.BrokenVideo, match="sessiz"):
        video._render_blueprint({"video": {"voice": True, "self_review": False}}, {"spec": doc})
