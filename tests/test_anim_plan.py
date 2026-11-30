import pytest

from edb import ROOT
from edb.anim.model import load_model
from edb.anim.plan import ReachError, build_plan, reach_problems
from edb.anim.spec import load_spec, resolve


def curl_spec(top_hand=(-0.22, -0.142, 1.342)):
    return resolve({"exercise": "dumbbell-curl", "duration_s": 2.4, "keys": [
        {"t": 0, "pelvis": {"loc": [0, 0, 0.98], "rot": [0, 0, 0]}, "spine": [0, 0, 0],
         "hands": [-0.22, -0.005, 0.907], "feet": [-0.11, 0.0, 0.09]},
        {"t": 0.45, "hands": list(top_hand)}]}, templates={})


def test_bench_press_plan_highlights_the_data_roles():
    plan = build_plan(ROOT, load_spec(ROOT, "barbell-bench-press"))
    colors = {b["muscle"]: b["color"] for b in plan["bellies"]}
    assert colors["pectoralis_major_sternocostal"] == "primary"
    assert colors["deltoid_anterior"] == colors["triceps_brachii_long_head"] == "secondary"
    assert colors["infraspinatus"] == "stabilizers"
    assert colors["gluteus_maximus"] == "muscle_idle"
    assert plan["frames"] == 72 and plan["keys"][-1]["frame"] == 73
    assert set(plan["cameras"]) == {"three_quarter", "top"}


def test_both_sides_are_built_and_deep_idle_muscles_hidden():
    plan = build_plan(ROOT, curl_spec())
    by_name = {b["name"]: b for b in plan["bellies"]}
    assert {"biceps_brachii.L", "biceps_brachii.R"} <= set(by_name)
    assert by_name["transversus_abdominis.L"]["hidden"] is True
    assert by_name["biceps_brachii.R"]["from_bone"] == "upper_arm.R"


def test_unreachable_hand_is_reported():
    problems = reach_problems(curl_spec(top_hand=(-0.22, -0.9, 2.2)), load_model(ROOT))
    assert any("hands.R" in p for p in problems)
    with pytest.raises(ReachError):
        build_plan(ROOT, curl_spec(top_hand=(-0.22, -0.9, 2.2)))


def test_plan_is_deterministic():
    spec = load_spec(ROOT, "barbell-bench-press")
    assert build_plan(ROOT, spec)["spec_hash"] == build_plan(ROOT, spec)["spec_hash"]


def test_body_is_built_from_shapes_and_mirrored_volumes():
    plan = build_plan(ROOT, curl_spec())
    shapes = {s["bone"]: s["shape"] for s in plan["segments"] if s.get("volume") is None}
    assert shapes["thigh.L"].startswith("taper:") and shapes["chest"] == "sphere"
    vols = {s["volume"]: s for s in plan["segments"] if s.get("volume")}
    left, right = vols["thumb.L"], vols["thumb.R"]
    assert right["bone"] == "hand.R"
    assert abs(left["matrix"][0][3] + right["matrix"][0][3]) < 1e-9 and left["matrix"][0][3] > 0
