"""Load the character model (rig, muscles, props, style) and map taxonomy muscles to drawable bellies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from edb import yamlio
from edb.anim.geometry import mirror_x

CITED_LEVELS = {"muscle", "portion"}
ROLES = ("primary", "secondary", "stabilizers")


@dataclass
class Model:
    rig: dict
    bones: dict[str, dict]        # name -> {head, tail, rx, ry, parent, segment}
    muscles: dict[str, list]      # taxonomy id -> bellies (left side)
    props: dict[str, dict]
    style: dict


def mirror_name(name: str | None) -> str | None:
    return name[:-2] + ".R" if name and name.endswith(".L") else name


def load_model(root: Path) -> Model:
    base = root / "animation"
    rig = yamlio.read(base / "rig.yaml")
    bones: dict[str, dict] = {}
    for b in rig["bones"]:
        entry = {"head": tuple(b["head"]), "tail": tuple(b["tail"]), "rx": b["rx"], "ry": b["ry"],
                 "parent": b.get("parent"), "segment": b.get("segment", True),
                 # body shape: taper (limb, `tail_scale` = radius at the tail / at the head), ellipsoid
                 # (`length_factor` > 1 makes neighbours overlap) or none (only `volumes` draw it)
                 "shape": b.get("shape", "taper"), "tail_scale": b.get("tail_scale", 1.0),
                 "length_factor": b.get("length_factor", 1.0)}
        bones[b["name"]] = entry
        if b["name"].endswith(".L"):
            bones[mirror_name(b["name"])] = {**entry, "head": mirror_x(entry["head"]), "tail": mirror_x(entry["tail"]),
                                            "parent": mirror_name(entry["parent"])}
    return Model(rig=rig, bones=bones, muscles=yamlio.read(base / "muscles.yaml") or {},
                 props=yamlio.read(base / "props.yaml") or {}, style=yamlio.read(base / "style.yaml"))


def _descendants(mid: str, taxonomy: dict[str, dict]) -> list[str]:
    out, frontier = [], [mid]
    while frontier:
        cur = frontier.pop()
        kids = [k for k, v in taxonomy.items() if v.get("parent") == cur]
        out += kids
        frontier += kids
    return out


def ancestors(mid: str, taxonomy: dict[str, dict]) -> list[str]:
    out, cur = [], taxonomy.get(mid, {}).get("parent")
    while cur:
        out.append(cur)
        cur = taxonomy.get(cur, {}).get("parent")
    return out


def drawable(mid: str, taxonomy: dict[str, dict], modelled: set[str]) -> list[str]:
    """Modelled ids that represent taxonomy id `mid`: itself, else its modelled descendants, else its nearest
    modelled ancestor (a head of a muscle drawn as a whole)."""
    if mid in modelled:
        return [mid]
    below = [d for d in _descendants(mid, taxonomy) if d in modelled]
    if below:
        return sorted(below)
    return [a for a in ancestors(mid, taxonomy) if a in modelled][:1]


def expand_highlights(muscles: dict, taxonomy: dict[str, dict], modelled: set[str]) -> dict[str, str]:
    """Modelled id -> role. A belly reached by two roles keeps the strongest (primary > secondary > stabilizers)."""
    roles: dict[str, str] = {}
    for role in reversed(ROLES):  # weakest first, strongest overwrites
        for mid in muscles.get(role, []):
            for d in drawable(mid, taxonomy, modelled):
                roles[d] = role
    return roles
