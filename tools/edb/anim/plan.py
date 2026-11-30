"""Resolved motion spec + character model + exercise data -> JSON scene plan for Blender.

All decisions (geometry, colours, framing) are made here, in tested Python; the Blender script only instantiates.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from edb.anim.geometry import (
    add,
    box_matrix,
    cross,
    cylinder_matrix,
    dot,
    euler_xyz_deg,
    frame,
    length,
    look_at,
    mat4,
    mirror_matrix,
    mirror_x,
    mul,
    normalize,
    posed_upper,
    segment_matrix,
    sphere_matrix,
    sub,
    surface_point,
    to_world,
)
from edb.anim.model import ROLES, Model, expand_highlights, load_model, mirror_name
from edb.build import load_valid

MODEL_NAME = "oedb-mannequin-2"


class ReachError(ValueError):
    pass


def hex_to_linear(c: str) -> list[float]:
    """sRGB hex -> linear RGB (Blender object colours are linear)."""
    out = []
    for i in (1, 3, 5):
        v = int(c[i:i + 2], 16) / 255
        out.append(round(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4, 5))
    return out


def _bone_name(model: Model, bone: str) -> str:
    return bone if bone in model.bones else f"{bone}.L"


def anchor_point(model: Model, anchor: dict, side: str) -> tuple[str, tuple, tuple]:
    """(bone, point, outward normal) of a muscle anchor, in armature space, for side 'L' or 'R'."""
    bone = _bone_name(model, anchor["bone"])
    b = model.bones[bone]
    args = (b["head"], b["tail"], anchor.get("t", 0.5), anchor.get("around", 0), b["rx"], b["ry"])
    p = surface_point(*args, anchor.get("depth", 1.0))
    n = sub(surface_point(*args, 1.0), surface_point(*args, 0.0))
    if side == "R":
        p, n, bone = mirror_x(p), mirror_x(n), mirror_name(bone)
    return bone, tuple(round(v, 5) for v in p), n


def belly_matrix(p0, p1, normal, width, thickness) -> list[list[float]]:
    """Rest matrix of a belly mesh spanning local y 0..1: Y towards the insertion, Z along the body surface normal."""
    y = normalize(sub(p1, p0))
    z = sub(normal, mul(y, dot(normal, y)))
    if length(z) < 1e-6:
        z = frame(y)[1]
    z = normalize(z)
    x = cross(y, z)
    return mat4((mul(x, width), mul(y, length(sub(p1, p0))), mul(z, thickness)), p0)


def _carried_by_chest(model: Model, bone: str | None) -> bool:
    while bone:
        if bone == "chest":
            return True
        bone = model.bones[bone]["parent"]
    return False


def _limb_root(model: Model, bone: str, key: dict):
    p = model.bones[bone]["head"]
    if _carried_by_chest(model, bone):
        p = posed_upper(p, model.bones["spine"]["head"], model.bones["chest"]["head"], key["spine"])
    return to_world(p, key["pelvis"]["loc"], key["pelvis"]["rot"])


def reach_problems(spec: dict, model: Model) -> list[str]:
    """Hands/feet targets must be reachable by the limb (2 cm tolerance) and not folded onto the joint."""
    limbs = {"hands": ("upper_arm", "forearm"), "feet": ("thigh", "shin")}
    problems = []
    for key in spec["keys"]:
        for field, (upper, lower) in limbs.items():
            if field not in key:
                continue  # held by a prop
            for side in ("L", "R"):
                u, lo = model.bones[f"{upper}.{side}"], model.bones[f"{lower}.{side}"]
                reach = length(sub(u["tail"], u["head"])) + length(sub(lo["tail"], lo["head"]))
                d = length(sub(key[field][side], _limb_root(model, f"{upper}.{side}", key)))
                if d > reach + 0.02:
                    problems.append(f"t={key['t']}: {field}.{side} is {d:.3f} m away, limb reach is {reach:.3f} m")
                elif d < 0.15 * reach:
                    problems.append(f"t={key['t']}: {field}.{side} is folded onto the joint ({d:.3f} m)")
    return problems


def _part_matrix(p: dict):
    if p["shape"] == "cylinder":
        return cylinder_matrix(p["from"], p["to"], p["radius"])
    if p["shape"] == "box":
        return box_matrix(p["center"], p["size"], p.get("rot", (0, 0, 0)))
    return sphere_matrix(p["center"], p.get("radii", p.get("radius")))


def _apply(m, p):
    return tuple(sum(m[i][k] * v for k, v in enumerate((*p, 1.0))) for i in range(3))


def _part_corners(part: dict) -> list[tuple]:
    m = part["matrix"]
    if part["shape"] == "box":
        local = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    elif part["shape"] == "cylinder":
        local = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (0, 1)]
    else:
        local = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return [_apply(m, p) for p in local]


def _prop_origin(attach: dict, key: dict):
    if "at" in attach:
        return tuple(attach["at"])
    if attach.get("grip_mid"):
        return add(mul(add(key["hands"]["L"], key["hands"]["R"]), 0.5), tuple(attach.get("offset", (0, 0, 0))))
    raise ValueError(f"unsupported prop attachment {attach!r} (supported: at, grip_mid)")


def _camera(direction, points, margin=1.12):
    d = normalize(direction)
    right = normalize(cross((0.0, 0.0, 1.0), d))
    up = cross(d, right)
    us = [dot(p, right) for p in points]
    vs = [dot(p, up) for p in points]
    ws = [dot(p, d) for p in points]
    center = add(add(mul(right, (min(us) + max(us)) / 2), mul(up, (min(vs) + max(vs)) / 2)),
                 mul(d, (min(ws) + max(ws)) / 2))
    scale = max(max(us) - min(us), max(vs) - min(vs)) * margin
    return {"matrix": look_at(add(center, mul(d, 8.0)), center), "ortho_scale": round(max(scale, 1.0), 4)}


def _volume_matrix(model: Model, v: dict, side: str):
    """Ellipsoid attached to a bone: centre on/inside the segment surface, radii along (lateral, front, axis)."""
    bone = _bone_name(model, v["bone"])
    b = model.bones[bone]
    center = surface_point(b["head"], b["tail"], v.get("t", 0.5), v.get("around", 0), b["rx"], b["ry"],
                           v.get("depth", 0.0))
    lat, f, a = frame(sub(b["tail"], b["head"]))
    if lat[0] < 0:
        lat = mul(lat, -1)
    r = euler_xyz_deg(v.get("rot", (0, 0, 0)))   # rotation in the (lateral, front, axis) frame
    basis = [lat, f, a]
    cols = []
    for j, radius in enumerate(v["radii"]):
        local = (r[0][j], r[1][j], r[2][j])
        cols.append(mul(add(add(mul(basis[0], local[0]), mul(basis[1], local[1])), mul(basis[2], local[2])), radius))
    m = mat4(cols, center)
    if side == "R":
        return mirror_name(bone), mirror_matrix(m)
    return bone, m


def body_segments(model: Model) -> tuple[list[dict], list[dict]]:
    """The mannequin body: tapered limbs, overlapping trunk ellipsoids, sculpting volumes (rig.yaml)."""
    segments, joints = [], []
    for n, b in model.bones.items():
        if not b["segment"] or b["shape"] == "none":
            continue
        if b["shape"] == "ellipsoid":
            half = length(sub(b["tail"], b["head"])) / 2 * b["length_factor"]
            lat, f, a = frame(sub(b["tail"], b["head"]))
            center = mul(add(b["head"], b["tail"]), 0.5)
            segments.append({"bone": n, "shape": "sphere",
                             "matrix": mat4((mul(lat, b["rx"]), mul(f, b["ry"]), mul(a, half)), center)})
            continue
        k = round(b["tail_scale"], 2)
        segments.append({"bone": n, "shape": f"taper:{k}",
                         "matrix": segment_matrix(b["head"], b["tail"], b["rx"], b["ry"])})
        joints.append({"bone": n, "center": b["tail"], "radius": round(min(b["rx"], b["ry"]) * k, 4)})
        if b["parent"] in (None, "pelvis") or model.bones[b["parent"]]["segment"] is False:
            joints.append({"bone": n, "center": b["head"], "radius": round(max(b["rx"], b["ry"]), 4)})
    for v in model.rig.get("volumes", []):
        sides = ("L", "R") if v["bone"] + ".L" in model.bones or v.get("mirror") else ("L",)
        for side in sides:
            bone, m = _volume_matrix(model, v, side)
            name = f"{v['name']}.{side}" if len(sides) == 2 else v["name"]
            segments.append({"bone": bone, "shape": "sphere", "matrix": m, "volume": name})
    return segments, joints


def build_plan(root: Path, spec: dict) -> dict:
    model = load_model(root)
    problems = reach_problems(spec, model)
    if problems:
        raise ReachError("; ".join(problems))
    ds = load_valid(root)
    exercise = ds.exercises[spec["exercise"]]
    style = model.style
    roles = expand_highlights(exercise["muscles"], ds.muscles, set(model.muscles))

    bellies = []
    bs = style.get("belly_scale", {})
    for mid, parts in sorted(model.muscles.items()):
        color = roles.get(mid, "muscle_idle")
        for i, part in enumerate(parts):
            for side in ("L", "R"):
                fb, fp, fn = anchor_point(model, part["from"], side)
                tb, tp, tn = anchor_point(model, part["to"], side)
                bellies.append({
                    "name": f"{mid}{'' if i == 0 else f'_{i}'}.{side}", "muscle": mid, "color": color,
                    "from_bone": fb, "to_bone": tb, "to_point": tp, "rest_length": round(length(sub(tp, fp)), 5),
                    "matrix": belly_matrix(fp, tp, normalize(add(fn, tn)), part["width"] * bs.get("width", 1),
                                           part["thickness"] * bs.get("thickness", 1)),
                    "hidden": part.get("layer") == "deep" and color == "muscle_idle"})

    bones = [{"name": n, "head": b["head"], "tail": b["tail"], "parent": b["parent"]} for n, b in model.bones.items()]
    segments, joints = body_segments(model)

    fps = style["fps"]
    frames = round(spec["duration_s"] * fps)
    keys = [{**k, "frame": round(k["t"] * frames) + 1} for k in spec["keys"]]

    props = []
    for p in spec.get("props", []):
        parts = [{"shape": q["shape"], "matrix": _part_matrix(q), "color": q["color"]}
                 for q in model.props[p["type"]]["parts"]]
        props.append({"id": p["id"], "type": p["type"], "attach": p["attach"], "parts": parts,
                      "grips": model.props[p["type"]].get("grips"),
                      "origins": [list(_prop_origin(p["attach"], k)) for k in keys]})

    ik = model.rig["ik"]
    chains = []
    for limb in ("arm", "leg"):
        c = ik[limb]
        for side in ("L", "R"):
            pole = tuple(c["pole_rest"]) if side == "L" else mirror_x(c["pole_rest"])
            chains.append({"bone": f"{c['bone']}.{side}", "chain": c["chain"], "target": f"{c['target']}.{side}",
                           "pole": f"{c['pole']}.{side}", "pole_rest": pole, "pole_angle_deg": c["pole_angle_deg"]})

    points = []
    for k in keys:
        loc, rot = k["pelvis"]["loc"], k["pelvis"]["rot"]
        for name in ("head", "pelvis"):
            b = model.bones[name]
            points += [to_world(b["head"], loc, rot), to_world(b["tail"], loc, rot)]
        for side in ("L", "R"):
            points.append(_limb_root(model, f"upper_arm.{side}", k))
            points += [k[f][side] for f in ("hands", "feet") if f in k]
    for p in props:
        for origin in p["origins"]:
            points += [add(c, origin) for part in p["parts"] for c in _part_corners(part)]
    view_dirs = {**style["views"], **spec.get("view_dirs", {})}
    cameras = {v: _camera(view_dirs[v], points) for v in spec.get("views", style["default_views"])}

    plan = {
        "exercise": spec["exercise"], "model": MODEL_NAME, "fps": fps, "frames": frames, "size": style["size"],
        "engine": style["engine"], "shading": style.get("shading", {}),
        "colors": {k: hex_to_linear(v) for k, v in style["colors"].items()},
        "bones": bones, "segments": segments, "joints": joints, "bellies": bellies,
        "ik": {"chains": chains, "flat": [f"{b}.{s}" for b in model.rig.get("flat_feet", []) for s in ("L", "R")]},
        "hands_attach": spec["hands"]["attach"] if isinstance(spec.get("hands"), dict) else None,
        "props": props, "keys": keys, "cameras": cameras,
        "roles": {r: sorted(m for m, v in roles.items() if v == r) for r in ROLES},
    }
    plan["spec_hash"] = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
    return plan
