"""Media metadata of generated animations, written into data/exercises/<id>.yaml (comments preserved)."""

from __future__ import annotations

import copy
import re

import yaml

LICENSE = "CC-BY-4.0"
AUTHOR = "Open Exercise DB contributors"
FORMATS = ("mp4", "webm", "webp")  # main file, alternate with transparency, poster


def slug(view: str) -> str:
    return view.replace("_", "-")


def media_entries(exercise_id: str, views: list[str], main: str, generated_by: dict) -> list[dict]:
    out = []
    for view in views:
        base = f"media/{exercise_id}/{slug(view)}"
        out.append({"id": slug(view), "kind": "animation", "path": f"{base}.mp4", "alternates": [f"{base}.webm"],
                    "poster": f"{base}.webp", "main": view == main, "angle": view, "license": LICENSE,
                    "author": AUTHOR, "generated_by": copy.deepcopy(generated_by)})  # no YAML anchors
    return out


def _dump_block(entries: list[dict]) -> str:
    body = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=110, default_flow_style=None)
    return "media:\n" + "".join(f"  {line}\n" for line in body.splitlines())


def replace_media_block(text: str, entries: list[dict], modified: str) -> str:
    """Replace the top-level `media:` entry (inline or block) and the `modified:` date."""
    lines = text.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith("media:"))
    end = start + 1
    while end < len(lines) and (lines[end].startswith((" ", "-")) or not lines[end].strip()):
        end += 1
    out = "".join(lines[:start]) + _dump_block(entries) + "".join(lines[end:])
    return re.sub(r"(?m)^modified: .*$", f"modified: {modified}", out)
