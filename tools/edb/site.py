"""Generate the static explorer site (_site/) from the same document as the JSON/SQLite builds."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from edb import ROOT
from edb.build import load_valid, to_document

SITE_SRC = "site"
# equipment categories that describe a support, not the kind of resistance: never offered as an "equipment type"
NOT_A_TYPE = {"support", "accessory"}


def _ancestors(nodes: list[dict]) -> dict[str, list[str]]:
    parent = {n["id"]: n.get("parent") for n in nodes}
    out = {}
    for node_id in parent:
        chain, cur = [], parent[node_id]
        while cur and cur not in chain:
            chain.append(cur)
            cur = parent.get(cur)
        out[node_id] = chain
    return out


def _unique(items) -> list:
    return list(dict.fromkeys(items))


def _equipment_types(ex: dict, category: dict[str, str]) -> list[str]:
    """What a user means by "machine / free weights / bodyweight…": the main equipment, or the body itself."""
    main = [e["id"] for e in ex["equipment"] if e["role"] == "primary"]
    main += [a for e in ex["equipment"] if e["role"] == "primary" for a in e.get("alternatives", [])]
    types = {category[i] for i in main if i in category} - NOT_A_TYPE
    if ex["biomechanics"]["resistance"] == "bodyweight":
        types.add("bodyweight")
        types.discard("none")
    if not types:
        types.add("none")
    return sorted(types)


def build_catalog(doc: dict) -> dict:
    """A lighter document for the browser, with hierarchies pre-expanded so that filters are simple lookups."""
    tax = doc["taxonomies"]
    m_anc = _ancestors(tax["muscles"])
    e_anc = _ancestors(tax["equipment"])
    e_cat = {e["id"]: e["category"] for e in tax["equipment"]}

    def with_ancestors(ids, anc):
        return _unique(x for i in ids for x in (i, *anc.get(i, [])))

    exercises = []
    for ex in doc["exercises"]:
        used = [e for e in ex["equipment"] if e["role"] != "optional"]
        eq_ids = [e["id"] for e in used] + [a for e in used for a in e.get("alternatives", [])]
        exercises.append({
            "id": ex["id"],
            "status": ex["status"],
            "difficulty": ex.get("difficulty"),
            "categories": ex["categories"],
            "variant_of": ex.get("variant_of"),
            "deprecated": ex.get("deprecated"),
            "equipment": ex["equipment"],
            "equipment_ids": with_ancestors(eq_ids, e_anc),
            "equipment_categories": _equipment_types(ex, e_cat),
            "muscles": ex["muscles"],
            "muscle_filter": {role: with_ancestors(ex["muscles"].get(role, []), m_anc)
                              for role in ("primary", "secondary", "stabilizers")},
            "bio": ex["biomechanics"],
            "tracking": ex["tracking"],
            "environment": ex.get("environment", []),
            "media": ex.get("media", []),
            "i18n": ex["i18n"],
        })
    return {
        "name": doc["name"],
        "version": doc["version"],
        "license": doc["license"],
        "attribution": doc["attribution"],
        "languages": [lang["code"] for lang in doc["languages"]],
        "reference_language": doc["reference_language"],
        "taxonomies": tax,
        "muscle_ancestors": m_anc,
        "exercises": exercises,
    }


def build_site(root: Path, out: Path) -> Path:
    doc = to_document(load_valid(root))
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(root / SITE_SRC, out, ignore=shutil.ignore_patterns("tests", "*.md", "package.json"))
    for ex in doc["exercises"]:   # copy only the media files that the data references
        for m in ex.get("media", []):
            for rel in [m["path"], *m.get("alternates", []), *([m["poster"]] if m.get("poster") else [])]:
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / rel, out / rel)
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / "catalog.json").write_text(
        json.dumps(build_catalog(doc), ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the static explorer site into _site/.")
    parser.add_argument("--out", type=Path, default=ROOT / "_site")
    args = parser.parse_args(argv)
    print(f"wrote {build_site(ROOT, args.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
