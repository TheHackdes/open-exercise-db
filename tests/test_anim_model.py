from edb import ROOT
from edb.anim.model import CITED_LEVELS, ancestors, expand_highlights, load_model
from edb.anim.spec import motion_ids
from edb.build import load_valid


def test_rig_mirrors_left_bones():
    m = load_model(ROOT)
    assert m.bones["upper_arm.R"]["head"][0] == -m.bones["upper_arm.L"]["head"][0]
    assert m.bones["forearm.R"]["parent"] == "upper_arm.R"


def test_props_parts_are_known_shapes_and_colors():
    m = load_model(ROOT)
    for name, prop in m.props.items():
        for part in prop["parts"]:
            assert part["shape"] in {"cylinder", "box", "sphere"}, name
            assert part["color"] in m.style["colors"], (name, part["color"])


def test_model_muscles_are_leaves_of_the_taxonomy():
    ds = load_valid(ROOT)
    m = load_model(ROOT)
    for mid, bellies in m.muscles.items():
        assert mid in ds.muscles and ds.muscles[mid]["level"] in CITED_LEVELS, mid
        assert not set(ancestors(mid, ds.muscles)) & set(m.muscles), f"{mid} and one of its ancestors are both modelled"
        for b in bellies:
            for end in ("from", "to"):
                bone = b[end]["bone"]
                assert bone in m.bones or f"{bone}.L" in m.bones, (mid, bone)


def test_highlight_expansion_and_precedence():
    ds = load_valid(ROOT)
    m = load_model(ROOT)
    roles = expand_highlights({"primary": ["pectoralis_major"], "secondary": [], "stabilizers": ["chest"]},
                              ds.muscles, set(m.muscles))
    assert roles["pectoralis_major_clavicular"] == "primary"   # muscle -> its modelled portions
    assert roles["serratus_anterior"] == "stabilizers"          # group -> every modelled muscle below it
    assert set(roles.values()) == {"primary", "stabilizers"}


def test_every_muscle_of_an_animated_exercise_is_drawable():
    ds = load_valid(ROOT)
    m = load_model(ROOT)
    for ex_id in motion_ids(ROOT):
        cited = ds.exercises[ex_id]["muscles"]
        for role in ("primary", "secondary", "stabilizers"):
            for mid in cited.get(role, []):
                assert expand_highlights({role: [mid]}, ds.muscles, set(m.muscles)), (ex_id, mid)
