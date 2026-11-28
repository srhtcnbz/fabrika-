from fabrika import shots


def test_split_long_s3d_keeps_total_and_words():
    sc = {"type": "s3d", "dur": 6.0, "say": "x", "objects": [], "camera": {"pos": [0, 0, 9], "dur": 6},
          "words": [[0, .8, "a"], [.9, 2.5, "b"], [2.6, 3.1, "c"], [3.2, 5.6, "d"]]}
    spec = {"scenes": [{"type": "hook", "dur": 2}, sc, {"type": "outro", "dur": 2}]}
    assert shots.split_long(spec) == 1
    a, b = spec["scenes"][1], spec["scenes"][2]
    assert abs(a["dur"] + b["dur"] - 6.0) < 1e-6 and b["shot"] == 2 and b["t0"] == a["dur"]
    assert [w[2] for w in a["words"]] + [w[2] for w in b["words"]] == ["a", "b", "c", "d"]
    assert b["words"][0][0] >= 0 and "dur" not in b["camera"] and "say" not in b


def test_short_and_diagram_untouched():
    spec = {"scenes": [{"type": "s3d", "dur": 4.0}, {"type": "diagram", "dur": 7.0}]}
    assert shots.split_long(spec) == 0 and len(spec["scenes"]) == 2


def test_illus_changes_motion():
    spec = {"scenes": [{"type": "illus", "dur": 5.5, "motion": "zoom_in", "src": "./_photos/i.jpg",
                        "words": [[0, 1, "a"], [1.1, 2.7, "b"], [2.8, 5, "c"]]}]}
    shots.split_long(spec)
    assert spec["scenes"][1]["motion"] == "pan_left" and spec["scenes"][1]["src"] == "./_photos/i.jpg"
