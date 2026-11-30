from fabrika import fragman, ideas

CH = {"id": "k", "fragman": {"per_day": 2, "min_age_h": 48, "adaylar": [
    {"id": "A", "konu": "Titanik", "tarz": "belgesel"}, {"id": "B", "konu": "Titanik", "tarz": "merak"},
    {"id": "C", "konu": "Mariana", "tarz": "belgesel"}]}}

def _q(*ids, day="d1"):
    return [dict(channel="k", fragman=i, day=day) for i in ids]

def test_pick_order_and_daily_cap():
    assert fragman.pick(CH, [], "d1")["id"] == "A"
    assert fragman.pick(CH, _q("A"), "d1")["id"] == "B"
    assert fragman.pick(CH, _q("A", "B"), "d1") is None          # günlük 2
    assert fragman.pick(CH, _q("A", "B"), "d2")["id"] == "C"
    assert fragman.pick(CH, _q("A", "B", "C", day="d0"), "d2") is None
    assert fragman.pick({"id": "k"}, [], "d1") is None

def test_report_winner_only_when_all_old_enough():
    perf = {"1": dict(fragman="A", views=900, avg_pct=60, engaged_pct=70, per_day=400, age_h=50),
            "2": dict(fragman="B", views=1500, avg_pct=40, engaged_pct=60, per_day=700, age_h=50),
            "3": dict(fragman="C", views=100, avg_pct=30, per_day=50, age_h=20)}
    assert not any("Kazanan" in l for l in fragman.report(CH, perf))
    perf["3"]["age_h"] = 49
    assert "Kazanan: A" in "\n".join(fragman.report(CH, perf))

def test_prompt_duration_switch():
    ideas.FRAGMAN[0] = None
    assert "36 sn" in ideas._sure_note()
    ideas.FRAGMAN[0] = (CH["fragman"]["adaylar"][0], 58)
    n = ideas._sure_note()
    assert "Titanik" in n and "50-58 sn" in n
    ideas.FRAGMAN[0] = None
