"""Öğrenme sinyali (14 Ara): doymuş videolar toplam izlenme ve geçilmeyen orana göre sıralanır; hiç dağıtılmayan video kötü örnek olmaz."""
from fabrika.analytics import distribution, distribution_line, learn_score, prompt_block


def v(title, views, age, engaged=None, avg=None):
    p = dict(title=title, views=views, age_h=age, per_day=round(views / max(1, age / 24), 1))
    if engaged is not None:
        p["engaged_pct"] = engaged
    if avg is not None:
        p["avg_pct"] = avg
    return p


def _perf():
    return {"yeni": v("Dünkü vasat", 600, 26, avg=90),            # eski ölçüde birinci: günde ~554 izlenme
            "eski_iyi": v("Eski rekor", 1700, 200, engaged=45.5, avg=67),
            "eski_iyi2": v("Eski ikinci", 1400, 160, engaged=52.5),
            "orta": v("Orta", 900, 120, engaged=30),
            "orta2": v("Orta iki", 700, 110, engaged=30),
            "zayif": v("Zayıf ama dağıtıldı", 240, 230, engaged=22),
            "zayif2": v("Zayıf iki", 150, 250, engaged=33),
            "olu": v("Hiç dağıtılmadı", 3, 135, engaged=33, avg=101)}


def _parts(text):
    top, low = text.split("EN KÖTÜ GİDENLER:")
    return top, low.split("İyi gidenlerin")[0]


def test_best_is_saturated_total_not_newest():
    top, low = _parts(prompt_block({"perf": _perf()}))
    assert "Eski rekor" in top and "Eski ikinci" in top
    assert "Dünkü vasat" not in top                 # 48 saatini doldurmadı: izlenmesi henüz doymadı
    assert "1700 izlenme" in top and "günde" not in top


def test_undistributed_video_is_not_a_bad_example():
    top, low = _parts(prompt_block({"perf": _perf()}))
    assert "Hiç dağıtılmadı" not in low
    assert "Zayıf ama dağıtıldı" in low and "Zayıf iki" in low


def test_engaged_rate_breaks_ties():
    assert learn_score(v("a", 1000, 100, engaged=50)) > learn_score(v("b", 1000, 100, engaged=25))
    assert learn_score(v("a", 1000, 100)) == learn_score(v("b", 1000, 100, engaged=33))


def test_falls_back_to_day_old_videos_when_few_are_saturated():
    perf = {i: v(f"Video {i}", 100 * (i + 1), 30) for i in range(4)}
    text = prompt_block({"perf": perf})
    assert "EN İYİ GİDENLER" in text and "Video 3" in _parts(text)[0]
    assert prompt_block({"perf": {i: v(str(i), 500, 10) for i in range(5)}}) == ""


def test_all_dead_pool_still_reports():
    perf = {i: v(f"Ölü {i}", i, 100) for i in range(6)}
    assert "EN KÖTÜ GİDENLER" in prompt_block({"perf": perf})


def test_distribution_counts_only_saturated():
    d = distribution(_perf())
    assert d == dict(n=7, dead=1, seed=3, big=1, median=700)
    assert "7 videodan 1 tanesi hiç dağıtılmadı" in distribution_line(_perf())
    assert distribution_line({}) == "" and distribution_line(None) == ""
    assert distribution_line({"a": v("genç", 5, 10)}) == ""
