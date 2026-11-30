"""python -m edb.anim check | render <ids…> [--all] [--force] [--size N]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from edb import ROOT
from edb.anim.render import RenderError, check, render
from edb.anim.spec import motion_ids


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edb.anim", description="Procedural exercise animations.")
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate every motion file (no Blender needed)")
    r = sub.add_parser("render", help="render animations into media/ and record them in data/exercises/")
    r.add_argument("ids", nargs="*")
    r.add_argument("--all", action="store_true")
    r.add_argument("--force", action="store_true", help="re-render even if the spec did not change")
    r.add_argument("--size", type=int, help="override the output size (pixels)")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems = check(args.root)
        errors = [p for p in problems if not p.startswith("WARNING")]
        for p in problems:
            print(p if p.startswith("WARNING") else f"ERROR {p}")
        print(f"{'OK' if not errors else 'FAILED'}: {len(motion_ids(args.root))} motion(s), {len(errors)} problem(s)")
        return 1 if errors else 0

    ids = motion_ids(args.root) if args.all else args.ids
    if not ids:
        parser.error("give exercise ids or --all")
    try:
        for ex_id in ids:
            render(args.root, ex_id, force=args.force, size=args.size)
    except RenderError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
