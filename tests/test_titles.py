"""YouTube başlığı kancadır; seri ve #Shorts açıklamadadır."""
from fabrika.titles import youtube_title, youtube_description, TITLE_MAX


def _item(**kw):
    base = {
        "title": "Ya Ay bir anda yok olsaydı?",
        "caption": "Ay olmasa gelgitler zayıflardı.",
        "hashtags": ["#uzay", "#bilim"],
        "series": "Uzayın Sırları",
        "series_no": 1,
    }
    base.update(kw)
    return base


def test_title_is_hook_only():
    t = youtube_title(_item())
    assert t == "Ya Ay bir anda yok olsaydı?"
    assert "Uzayın Sırları" not in t
    assert "#Shorts" not in t
    assert "#" not in t


def test_strips_series_prefix_and_shorts_suffix():
    t = youtube_title(_item(title="Uzayın Sırları #1: Ya Ay yok olsaydı? #Shorts"))
    assert t == "Ya Ay yok olsaydı?"
    assert "Uzayın Sırları" not in t
    assert "#Shorts" not in t


def test_title_truncated():
    long = "A" * 250
    t = youtube_title(_item(title=long))
    assert t == "A" * TITLE_MAX
    assert len(t) == TITLE_MAX


def test_description_has_series_and_shorts():
    d = youtube_description(_item())
    assert d.startswith("Uzayın Sırları #1\n")
    assert "Ay olmasa gelgitler zayıflardı." in d
    assert "#uzay" in d and "#bilim" in d
    assert d.strip().endswith("#Shorts")
    assert "Ya Ay" not in d  # title is not duplicated unless it was in caption


def test_description_without_series():
    d = youtube_description(_item(series=None, series_no=None))
    assert "Uzayın Sırları" not in d
    assert d.strip().endswith("#Shorts")
    assert "Ay olmasa" in d


def test_empty_title_fallback():
    assert youtube_title(_item(title="")) == "Bunu biliyor muydun?"
