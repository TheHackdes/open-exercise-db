"""Create the three files of a new exercise (data + en + fr) from a few answers.

    python -m edb.new                      # asks questions
    python -m edb.new cable-fly --category strength --equipment cable_station:primary \
        --pattern shoulder_horizontal_adduction --mechanics isolation --laterality bilateral \
        --resistance external_load --tracking reps,weight --primary pectoralis_major \
        --secondary deltoid_anterior --name-en "Cable fly" --name-fr "Écarté à la poulie"

The generated text files contain TODO / À COMPLÉTER placeholders: the validator refuses them until
you replace them with real text. Then run `python -m edb.stamp fr <id>` and `python -m edb.validate`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

from . import ROOT
from .dataset import load

ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _ask(prompt: str, allowed: set[str] | None = None, many: bool = False, optional: bool = False) -> Any:
    hint = ""
    if allowed:
        hint = f" ({len(allowed)} choices, '?' to list)"
    while True:
        raw = input(f"{prompt}{hint}: ").strip()
        if raw == "?" and allowed:
            print(", ".join(sorted(allowed)))
            continue
        if not raw:
            if optional:
                return [] if many else None
            continue
        values = [v.strip() for v in raw.split(",") if v.strip()] if many else [raw]
        unknown = [v.split(":")[0] for v in values if allowed and v.split(":")[0] not in allowed]
        if unknown:
            print(f"unknown: {', '.join(unknown)}")
            continue
        return values if many else values[0]


def _flow(values: list[str]) -> str:
    return "[" + ", ".join(values) + "]"


def render_exercise(a: dict, today: str) -> str:
    equipment = "\n".join(f"  - {{id: {eid}, role: {role}}}" for eid, role in a["equipment"])
    bio = [
        f"  movement_pattern: {a['pattern']}",
        f"  mechanics: {a['mechanics']}",
        f"  laterality: {a['laterality']}",
        f"  resistance: {a['resistance']}",
    ]
    for key in ("force", "kinetic_chain", "body_position"):
        if a.get(key):
            bio.append(f"  {key}: {a[key]}")
    for key in ("contraction", "planes", "joints"):
        if a.get(key):
            bio.append(f"  {key}: {_flow(a[key])}")
    return (
        f"id: {a['id']}\n"
        "status: proposed\n"
        f"categories: {_flow(a['categories'])}\n"
        f"difficulty: {a.get('difficulty') or 'null'}\n"
        f"tracking: {_flow(a['tracking'])}\n"
        "biomechanics:\n" + "\n".join(bio) + "\n"
        "equipment:\n" + equipment + "\n"
        "environment: []\n"
        "muscles:\n"
        f"  primary: {_flow(a['primary'])}\n"
        f"  secondary: {_flow(a['secondary'])}\n"
        f"  stabilizers: {_flow(a['stabilizers'])}\n"
        "variant_of: null\n"
        "media: []\n"
        "references: []\n"
        "deprecated: null\n"
        f"created: {today}\n"
        f"modified: {today}\n"
    )


def render_text(name: str, lang: str) -> str:
    if lang == "fr":
        todo = "À COMPLÉTER"
    else:
        todo = "TODO"
    return (
        f'name: "{name}"\n'
        "aliases: []\n"
        f'description: "{todo}"\n'
        "instructions:\n"
        f'  - "{todo}"\n'
        "tips: []\n"
        "common_mistakes: []\n"
        "status: draft\n"
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m edb.new", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("id", nargs="?")
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--category", help="comma-separated category ids")
    p.add_argument("--equipment", help="comma-separated id:role (role = primary|secondary|optional)")
    p.add_argument("--pattern")
    p.add_argument("--mechanics")
    p.add_argument("--laterality")
    p.add_argument("--resistance")
    p.add_argument("--tracking", help="comma-separated, e.g. reps,weight")
    p.add_argument("--primary")
    p.add_argument("--secondary", default=None)
    p.add_argument("--stabilizers", default=None)
    p.add_argument("--name-en")
    p.add_argument("--name-fr")
    args = p.parse_args(argv)

    ds = load(args.root)
    vocab = {k: set(v) for k, v in ds.vocabularies.items()}

    def split(value):
        return [v.strip() for v in value.split(",") if v.strip()] if value else []

    exercise_id = args.id or _ask("Exercise id (english, kebab-case, e.g. cable-fly)")
    if not ID_RE.match(exercise_id):
        print(f"invalid id {exercise_id!r}: use lowercase words separated by hyphens")
        return 2
    if exercise_id in ds.exercises or (args.root / "data/exercises" / f"{exercise_id}.yaml").exists():
        print(f"{exercise_id!r} already exists")
        return 2

    a: dict = {"id": exercise_id}
    a["categories"] = split(args.category) or _ask("Categories", set(ds.categories), many=True)
    raw_equipment = split(args.equipment) or _ask(
        "Equipment as id:role (e.g. barbell:primary,bench_flat:secondary)", set(ds.equipment), many=True)
    a["equipment"] = [tuple((item.split(":") + ["primary"])[:2]) for item in raw_equipment]
    a["pattern"] = args.pattern or _ask("Movement pattern", vocab["movement_pattern"])
    a["mechanics"] = args.mechanics or _ask("Mechanics", vocab["mechanics"])
    a["laterality"] = args.laterality or _ask("Laterality", vocab["laterality"])
    a["resistance"] = args.resistance or _ask("Resistance", vocab["resistance"])
    a["tracking"] = split(args.tracking) or _ask("Tracking (e.g. reps,weight)", vocab["tracking"], many=True)
    muscles = set(ds.muscles)
    a["primary"] = split(args.primary) or _ask("Primary muscles", muscles, many=True)
    a["secondary"] = (split(args.secondary) if args.secondary is not None
                      else _ask("Secondary muscles (empty = none)", muscles, many=True, optional=True))
    a["stabilizers"] = (split(args.stabilizers) if args.stabilizers is not None
                        else _ask("Stabilizers (empty = none)", muscles, many=True, optional=True))
    name_en = args.name_en or _ask("English name")
    name_fr = args.name_fr or _ask("French name (empty = add later)", optional=True)

    today = dt.date.today().isoformat()
    files = {
        args.root / "data/exercises" / f"{exercise_id}.yaml": render_exercise(a, today),
        args.root / "i18n/en/exercises" / f"{exercise_id}.yaml": render_text(name_en, "en"),
    }
    if name_fr:
        files[args.root / "i18n/fr/exercises" / f"{exercise_id}.yaml"] = render_text(name_fr, "fr")
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"created {path.relative_to(args.root)}")
    print("Next: replace TODO / À COMPLÉTER texts, then run `python -m edb.stamp fr "
          f"{exercise_id}` and `python -m edb.validate`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
