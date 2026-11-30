"""Record that translations are in sync with the current reference-language text.

    python -m edb.stamp fr barbell-bench-press push-up   # stamp some exercises
    python -m edb.stamp fr --all                          # stamp every fr translation

Run it only after checking that the translation says the same thing as the English text.
It writes (or updates) the `based_on:` line; comments and layout of the file are kept.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import ROOT, yamlio
from .fingerprint import fingerprint

LINE = re.compile(r"^based_on:.*$", re.MULTILINE)


def stamp(root: Path, lang: str, exercise_id: str, reference: str = "en") -> str:
    source = root / "i18n" / reference / "exercises" / f"{exercise_id}.yaml"
    target = root / "i18n" / lang / "exercises" / f"{exercise_id}.yaml"
    if not source.exists():
        raise FileNotFoundError(f"no {reference} text: {source.relative_to(root)}")
    if not target.exists():
        raise FileNotFoundError(f"no {lang} translation: {target.relative_to(root)}")
    value = fingerprint(yamlio.read(source))
    line = f'based_on: "{value}"'  # quoted: an all-digit fingerprint must stay a string
    text = target.read_text(encoding="utf-8")
    if LINE.search(text):
        text = LINE.sub(line, text, count=1)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    target.write_text(text, encoding="utf-8")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edb.stamp", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("lang")
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    ids = args.ids
    if args.all:
        ids = sorted(p.stem for p in (args.root / "i18n" / args.lang / "exercises").glob("*.yaml"))
    if not ids:
        parser.error("give exercise ids or --all")
    for exercise_id in ids:
        print(f"{args.lang}/{exercise_id}: based_on {stamp(args.root, args.lang, exercise_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
