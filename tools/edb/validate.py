"""Validate the dataset.

    python -m edb.validate                    # errors fail (exit 1), warnings are shown
    python -m edb.validate --strict           # warnings fail too
    python -m edb.validate --baseline v0.1.0  # also refuse ids removed since that git ref
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from . import ROOT, rules, yamlio
from .dataset import TAXONOMIES, Dataset, load


def _git(root: Path, *args: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def baseline_ids(root: Path, ref: str) -> dict[str, set[str]] | None:
    """Ids present at a git ref, or None when the ref does not exist (e.g. no release yet)."""
    if _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}") is None:
        return None
    listing = _git(root, "ls-tree", "-r", "--name-only", ref, "data/exercises") or ""
    ids: dict[str, set[str]] = {
        "exercises": {
            Path(line).stem for line in listing.splitlines() if line.endswith(".yaml")
        }
    }
    for name in TAXONOMIES:
        text = _git(root, "show", f"{ref}:data/taxonomy/{name}.yaml")
        entries = yamlio.loads(text) if text else []
        ids[name] = {entry["id"] for entry in entries or []}
    return ids


def validate(root: Path = ROOT, baseline: str | None = None) -> Dataset:
    ds = rules.run(load(root))
    if baseline:
        old = baseline_ids(root, baseline)
        if old is None:
            print(f"note: baseline {baseline!r} not found, id-removal check skipped")
        else:
            rules.check_removed_ids(ds, old)
    return ds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edb.validate", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--baseline", help="git ref of the last release (ids must still exist)")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args(argv)

    ds = validate(args.root, args.baseline)
    errors = [i for i in ds.issues if i.level == "error"]
    warnings = [i for i in ds.issues if i.level == "warning"]
    for issue in sorted(set(ds.issues), key=lambda i: (i.level != "error", i.path, i.message)):
        print(issue)
    languages = ", ".join(sorted(ds.translations)) or "none"
    summary = (
        f"{len(ds.exercises)} exercises, {len(ds.muscles)} muscles, {len(ds.equipment)} equipment, "
        f"languages: {languages} — {len(errors)} error(s), {len(warnings)} warning(s)"
    )
    failed = bool(errors) or (args.strict and bool(warnings))
    print(("FAILED: " if failed else "OK: ") + summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
