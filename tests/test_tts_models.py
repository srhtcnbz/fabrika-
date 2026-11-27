from fabrika.tts_models import DEFAULT_MODELS, is_transient, model_chain, retry_rounds


def test_model_chain_default():
    assert model_chain("") == DEFAULT_MODELS


def test_model_chain_env_prepended_stripped_deduped():
    got = model_chain(" gemini-x , gemini-3.8-flash-tts,,")
    assert got[0] == "gemini-x" and got[1] == "gemini-3.8-flash-tts"
    assert len(got) == len(set(got)) == len(DEFAULT_MODELS) + 1


def test_is_transient():
    assert is_transient(429) and is_transient(503)
    assert not is_transient(400) and not is_transient(403) and not is_transient(200)


def test_retry_rounds():
    assert retry_rounds("0") == 0
    assert retry_rounds("2") == 2
    assert retry_rounds("99") == 3
    assert retry_rounds("abc") == 1
    assert retry_rounds(None) == 1
