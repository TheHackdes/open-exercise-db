import pytest

from edb.anim.spec import SpecError, resolve


def base(**over):
    spec = {"exercise": "dumbbell-curl", "duration_s": 2, "loop": True, "keys": [
        {"t": 0, "pelvis": {"loc": [0, 0, 0.98], "rot": [0, 0, 0]}, "spine": [0, 0, 0],
         "hands": [-0.22, 0, 0.91], "feet": [-0.11, 0, 0.09]},
        {"t": 0.5, "hands": [-0.22, -0.14, 1.34]}]}
    spec.update(over)
    return spec


def test_symmetry_and_carry_forward():
    keys = resolve(base(), templates={})["keys"]
    assert keys[0]["hands"] == {"R": (-0.22, 0, 0.91), "L": (0.22, 0, 0.91)}
    assert keys[1]["feet"] == keys[0]["feet"]
    assert keys[1]["pelvis"]["loc"] == (0, 0, 0.98)


def test_loop_appends_first_pose_at_one():
    keys = resolve(base(), templates={})["keys"]
    assert keys[-1]["t"] == 1 and keys[-1]["hands"] == keys[0]["hands"]


def test_template_merge():
    tpl = {"duration_s": 3, "views": ["side"], "keys": base()["keys"]}
    out = resolve({"exercise": "hammer-curl", "extends": "elbow_flexion"}, templates={"elbow_flexion": tpl})
    assert out["duration_s"] == 3 and out["exercise"] == "hammer-curl" and len(out["keys"]) == 3


def test_hands_held_by_a_prop_need_no_hand_keys():
    spec = base(hands={"attach": "bar"})
    del spec["keys"][0]["hands"]
    del spec["keys"][1]["hands"]
    assert "hands" not in resolve(spec, templates={})["keys"][0]


@pytest.mark.parametrize("bad, msg", [
    ({"keys": [{"t": 0.5}]}, "first key"),
    ({"duration_s": 20}, "duration"),
    ({"extends": "nope"}, "unknown template"),
])
def test_errors(bad, msg):
    with pytest.raises(SpecError, match=msg):
        resolve(base(**bad), templates={})


def test_non_increasing_t():
    spec = base()
    spec["keys"][1]["t"] = 0
    with pytest.raises(SpecError, match="increasing"):
        resolve(spec, templates={})
