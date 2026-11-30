"""Motion specs: templates, symmetry, carry-forward and loop closing. Pure data -> pure data."""

from __future__ import annotations

import copy
from pathlib import Path

from edb import yamlio
from edb.anim.geometry import mirror_x

PAIRED = ("hands", "feet", "elbows", "knees")
CARRIED = ("pelvis", "spine", *PAIRED)


class SpecError(ValueError):
    pass


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def _pair(value) -> dict:
    """A list is the RIGHT side (-X); the left side is its mirror. A dict gives both sides explicitly."""
    if isinstance(value, dict):
        return {"L": tuple(value["L"]), "R": tuple(value["R"])}
    right = tuple(value)
    return {"R": right, "L": mirror_x(right)}


def resolve(spec: dict, templates: dict[str, dict]) -> dict:
    spec = copy.deepcopy(spec)
    if "extends" in spec:
        name = spec.pop("extends")
        if name not in templates:
            raise SpecError(f"unknown template {name!r}")
        spec = _merge(templates[name], spec)
    duration = spec.get("duration_s", 2.4)
    if not 0.8 <= duration <= 8:
        raise SpecError(f"duration_s must be within 0.8..8 s, got {duration}")
    keys = spec.get("keys") or []
    hands_held = isinstance(spec.get("hands"), dict) and "attach" in spec["hands"]
    required = ("pelvis", "spine", "feet") if hands_held else ("pelvis", "spine", "hands", "feet")
    if not keys or any(f not in keys[0] for f in required):
        raise SpecError(f"the first key must define {', '.join(required)}")
    if keys[0].get("t", 0) != 0:
        raise SpecError("the first key must be at t = 0")
    out: list[dict] = []
    prev: dict = {}
    for raw in keys:
        key = {"t": float(raw.get("t", 0))}
        if out and key["t"] <= out[-1]["t"]:
            raise SpecError("key times must be strictly increasing")
        if not 0 <= key["t"] < 1:
            raise SpecError("key times must be within [0, 1)")
        for field in CARRIED:
            if field in raw:
                v = raw[field]
                if field == "pelvis":
                    before = prev.get("pelvis", {"loc": (0, 0, 0.98), "rot": (0, 0, 0)})
                    v = {"loc": tuple(v.get("loc", before["loc"])), "rot": tuple(v.get("rot", before["rot"]))}
                elif field in PAIRED:
                    v = _pair(v)
                else:
                    v = tuple(v)
                key[field] = v
            elif field in prev:
                key[field] = prev[field]
        out.append(key)
        prev = key
    loop = spec.get("loop", True)
    if loop:
        out.append({**copy.deepcopy(out[0]), "t": 1.0})
    spec.update(keys=out, duration_s=duration, loop=loop)
    return spec


def load_templates(root: Path) -> dict[str, dict]:
    folder = root / "animation" / "templates"
    return {p.stem: yamlio.read(p) for p in sorted(folder.glob("*.yaml"))} if folder.is_dir() else {}


def motion_ids(root: Path) -> list[str]:
    return sorted(p.stem for p in (root / "animation" / "motions").glob("*.yaml"))


def load_spec(root: Path, exercise_id: str) -> dict:
    path = root / "animation" / "motions" / f"{exercise_id}.yaml"
    spec = yamlio.read(path)
    if spec.get("exercise") != exercise_id:
        raise SpecError(f"{path.name}: 'exercise' must be {exercise_id!r}")
    return resolve(spec, load_templates(root))
