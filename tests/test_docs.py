"""Relative links in the Markdown documentation must point to existing files."""

import re

from edb import ROOT

LINK = re.compile(r"\]\(([^)\s]+)\)")


def markdown_files():
    skip = {".venv", ".git", ".hermes", "dist", "_site", "node_modules"}
    for path in ROOT.rglob("*.md"):
        if not skip & set(path.relative_to(ROOT).parts):
            yield path


def test_relative_links_exist():
    broken = []
    for path in markdown_files():
        for target in LINK.findall(path.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            file_part = target.split("#", 1)[0]
            if file_part and not (path.parent / file_part).exists():
                broken.append(f"{path.relative_to(ROOT)} -> {target}")
    assert broken == []
