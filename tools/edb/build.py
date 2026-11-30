"""Build the distributed files from the YAML sources.

    python -m edb.build                  # dist/exercise-db.json, dist/exercise-db.sqlite, dist/SHA256SUMS
    python -m edb.build --catalog        # also regenerate docs/catalog/
    python -m edb.build --check-catalog  # fail if docs/catalog/ is out of date (used by CI)

The build refuses to run when the dataset has validation errors. Output is deterministic:
building twice from the same sources gives byte-identical files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from . import ROOT, rules
from .dataset import Dataset, load

JSON_NAME = "exercise-db.json"
SQLITE_NAME = "exercise-db.sqlite"
TRANSLATION_FIELDS = ("name", "aliases", "description", "instructions", "tips", "common_mistakes",
                      "status", "based_on")
MULTI_VALUED = {"contraction": "contraction", "planes": "plane", "joints": "joint"}


class BuildError(Exception):
    pass


# ---- JSON ------------------------------------------------------------------------------------
def _labels(ds: Dataset, kind: str, node_id: str, vocab: str | None = None) -> dict:
    out = {}
    for lang in sorted(ds.labels):
        source = ds.labels[lang].get(kind, {})
        if vocab is not None:
            source = source.get(vocab, {})
        if node_id in source:
            out[lang] = source[node_id]
    return out


def _with_labels(ds: Dataset, kind: str, entries: dict[str, dict]) -> list[dict]:
    return [{**entries[i], "labels": _labels(ds, kind, i)} for i in sorted(entries)]


def to_document(ds: Dataset) -> dict:
    """The complete dataset as one JSON-serialisable document (format documented in DATA_MODEL.md)."""
    m = ds.manifest
    exercises = []
    for ex_id in sorted(ds.exercises):
        texts = {lang: ds.translations[lang][ex_id] for lang in sorted(ds.translations)
                 if ex_id in ds.translations[lang]}
        exercises.append({**ds.exercises[ex_id], "i18n": texts})
    return {
        "name": m["name"],
        "version": m["version"],
        "schema_version": m["schema_version"],
        "license": m["license"],
        "attribution": m["attribution"],
        "homepage": m.get("homepage"),
        "reference_language": m["reference_language"],
        "languages": m["languages"],
        "taxonomies": {
            "muscles": _with_labels(ds, "muscles", ds.muscles),
            "equipment": _with_labels(ds, "equipment", ds.equipment),
            "categories": _with_labels(ds, "categories", ds.categories),
            "vocabularies": {
                vocab: [{**entries[i], "labels": _labels(ds, "vocabularies", i, vocab)}
                        for i in sorted(entries)]
                for vocab, entries in sorted(ds.vocabularies.items())
            },
        },
        "references": [ds.references[i] for i in sorted(ds.references)],
        "exercises": exercises,
    }


def write_json(document: dict, path: Path) -> None:
    text = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=1)
    path.write_text(text + "\n", encoding="utf-8")


# ---- SQLite ----------------------------------------------------------------------------------
SQL_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE language (code TEXT PRIMARY KEY, required INTEGER NOT NULL, fallback TEXT,
                       is_reference INTEGER NOT NULL);
CREATE TABLE muscle (id TEXT PRIMARY KEY, level TEXT NOT NULL, parent_id TEXT REFERENCES muscle(id),
                     latin TEXT, model_regions_json TEXT);
CREATE TABLE equipment (id TEXT PRIMARY KEY, category TEXT NOT NULL,
                        parent_id TEXT REFERENCES equipment(id));
CREATE TABLE category (id TEXT PRIMARY KEY, parent_id TEXT REFERENCES category(id),
                       requires_reference INTEGER NOT NULL);
CREATE TABLE vocabulary (vocabulary TEXT NOT NULL, id TEXT NOT NULL, parent_id TEXT,
                         PRIMARY KEY (vocabulary, id));
-- kind: muscle | equipment | category | vocabulary name (movement_pattern, joint, ...)
CREATE TABLE label (kind TEXT NOT NULL, id TEXT NOT NULL, lang TEXT NOT NULL, name TEXT NOT NULL,
                    synonyms_json TEXT, description TEXT, PRIMARY KEY (kind, id, lang));
CREATE TABLE reference (id TEXT PRIMARY KEY, type TEXT NOT NULL, citation TEXT NOT NULL, year INTEGER,
                        doi TEXT, isbn TEXT, url TEXT, license TEXT);
CREATE TABLE exercise (
  id TEXT PRIMARY KEY, status TEXT NOT NULL, difficulty TEXT,
  movement_pattern TEXT NOT NULL, force TEXT, mechanics TEXT NOT NULL, laterality TEXT NOT NULL,
  kinetic_chain TEXT, resistance TEXT NOT NULL, body_position TEXT,
  variant_of TEXT REFERENCES exercise(id),
  deprecated_since TEXT, replaced_by TEXT REFERENCES exercise(id), deprecation_reason TEXT,
  created TEXT NOT NULL, modified TEXT NOT NULL);
CREATE TABLE exercise_category (exercise_id TEXT NOT NULL REFERENCES exercise(id),
  category_id TEXT NOT NULL REFERENCES category(id), PRIMARY KEY (exercise_id, category_id));
CREATE TABLE exercise_muscle (exercise_id TEXT NOT NULL REFERENCES exercise(id),
  muscle_id TEXT NOT NULL REFERENCES muscle(id),
  role TEXT NOT NULL CHECK (role IN ('primary', 'secondary', 'stabilizer')),
  PRIMARY KEY (exercise_id, muscle_id));
CREATE TABLE exercise_equipment (exercise_id TEXT NOT NULL REFERENCES exercise(id),
  equipment_id TEXT NOT NULL REFERENCES equipment(id),
  role TEXT NOT NULL CHECK (role IN ('primary', 'secondary', 'optional')),
  alternatives_json TEXT NOT NULL, position INTEGER NOT NULL, PRIMARY KEY (exercise_id, equipment_id));
-- multi-valued attributes: tracking, contraction, plane, joint, environment
CREATE TABLE exercise_attribute (exercise_id TEXT NOT NULL REFERENCES exercise(id),
  vocabulary TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY (exercise_id, vocabulary, value));
CREATE TABLE exercise_reference (exercise_id TEXT NOT NULL REFERENCES exercise(id),
  reference_id TEXT NOT NULL REFERENCES reference(id), PRIMARY KEY (exercise_id, reference_id));
CREATE TABLE exercise_translation (exercise_id TEXT NOT NULL REFERENCES exercise(id), lang TEXT NOT NULL,
  name TEXT NOT NULL, aliases_json TEXT NOT NULL, description TEXT, instructions_json TEXT,
  tips_json TEXT, common_mistakes_json TEXT, status TEXT NOT NULL, based_on TEXT,
  PRIMARY KEY (exercise_id, lang));
CREATE TABLE media (exercise_id TEXT NOT NULL REFERENCES exercise(id), id TEXT NOT NULL,
  kind TEXT NOT NULL, path TEXT NOT NULL, is_main INTEGER NOT NULL, data_json TEXT NOT NULL,
  PRIMARY KEY (exercise_id, id));
CREATE INDEX exercise_muscle_by_muscle ON exercise_muscle (muscle_id, role);
CREATE INDEX exercise_equipment_by_equipment ON exercise_equipment (equipment_id);
-- every (ancestor, descendant) pair of the muscle tree, including (x, x):
-- filter by a group with  muscle_id IN (SELECT descendant_id FROM muscle_closure WHERE ancestor_id = ?)
CREATE VIEW muscle_closure AS
  WITH RECURSIVE c(ancestor_id, descendant_id) AS (
    SELECT id, id FROM muscle
    UNION ALL
    SELECT c.ancestor_id, m.id FROM c JOIN muscle m ON m.parent_id = c.descendant_id)
  SELECT ancestor_id, descendant_id FROM c;
"""


def _j(value) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, sort_keys=True)


def write_sqlite(ds: Dataset, path: Path) -> None:
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    try:
        con.executescript(SQL_SCHEMA)
        m = ds.manifest
        con.execute(f"PRAGMA user_version = {int(m['schema_version'])}")
        for key in ("name", "version", "schema_version", "license", "attribution", "homepage",
                    "reference_language"):
            if m.get(key) is not None:
                con.execute("INSERT INTO meta VALUES (?, ?)", (key, str(m[key])))
        for lang in m["languages"]:
            con.execute("INSERT INTO language VALUES (?, ?, ?, ?)",
                        (lang["code"], int(lang["required"]), lang.get("fallback"),
                         int(lang["code"] == m["reference_language"])))
        for i in sorted(ds.muscles):
            x = ds.muscles[i]
            con.execute("INSERT INTO muscle VALUES (?, ?, ?, ?, ?)",
                        (i, x["level"], x.get("parent"), x.get("latin"), _j(x.get("model_regions"))))
        for i in sorted(ds.equipment):
            x = ds.equipment[i]
            con.execute("INSERT INTO equipment VALUES (?, ?, ?)", (i, x["category"], x.get("parent")))
        for i in sorted(ds.categories):
            x = ds.categories[i]
            con.execute("INSERT INTO category VALUES (?, ?, ?)",
                        (i, x.get("parent"), int(bool(x.get("requires_reference")))))
        for vocab in sorted(ds.vocabularies):
            for i in sorted(ds.vocabularies[vocab]):
                con.execute("INSERT INTO vocabulary VALUES (?, ?, ?)",
                            (vocab, i, ds.vocabularies[vocab][i].get("parent")))
        kinds = {"muscles": "muscle", "equipment": "equipment", "categories": "category"}
        for lang in sorted(ds.labels):
            for file_name, kind in kinds.items():
                for i, label in sorted(ds.labels[lang].get(file_name, {}).items()):
                    con.execute("INSERT INTO label VALUES (?, ?, ?, ?, ?, ?)",
                                (kind, i, lang, label["name"], _j(label.get("synonyms")),
                                 label.get("description")))
            for vocab, entries in sorted(ds.labels[lang].get("vocabularies", {}).items()):
                for i, label in sorted(entries.items()):
                    con.execute("INSERT INTO label VALUES (?, ?, ?, ?, ?, ?)",
                                (vocab, i, lang, label["name"], _j(label.get("synonyms")),
                                 label.get("description")))
        for i in sorted(ds.references):
            r = ds.references[i]
            con.execute("INSERT INTO reference VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (i, r["type"], r["citation"], r.get("year"), r.get("doi"), r.get("isbn"),
                         r.get("url"), r.get("license")))
        for ex_id in sorted(ds.exercises):
            ex = ds.exercises[ex_id]
            bio = ex["biomechanics"]
            dep = ex.get("deprecated") or {}
            con.execute(
                "INSERT INTO exercise VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ex_id, ex["status"], ex.get("difficulty"), bio["movement_pattern"], bio.get("force"),
                 bio["mechanics"], bio["laterality"], bio.get("kinetic_chain"), bio["resistance"],
                 bio.get("body_position"), ex.get("variant_of"), dep.get("since"),
                 dep.get("replaced_by"), dep.get("reason"), ex["created"], ex["modified"]))
            for c in ex["categories"]:
                con.execute("INSERT INTO exercise_category VALUES (?, ?)", (ex_id, c))
            for role, db_role in (("primary", "primary"), ("secondary", "secondary"),
                                  ("stabilizers", "stabilizer")):
                for muscle in ex["muscles"][role]:
                    con.execute("INSERT INTO exercise_muscle VALUES (?, ?, ?)", (ex_id, muscle, db_role))
            for position, item in enumerate(ex["equipment"]):
                con.execute("INSERT INTO exercise_equipment VALUES (?, ?, ?, ?, ?)",
                            (ex_id, item["id"], item["role"], _j(item.get("alternatives", [])), position))
            attributes = [("tracking", v) for v in ex["tracking"]]
            attributes += [("environment", v) for v in ex.get("environment", [])]
            for field_name, vocab in MULTI_VALUED.items():
                attributes += [(vocab, v) for v in bio.get(field_name, [])]
            for vocab, value in attributes:
                con.execute("INSERT INTO exercise_attribute VALUES (?, ?, ?)", (ex_id, vocab, value))
            for ref in ex.get("references", []):
                con.execute("INSERT INTO exercise_reference VALUES (?, ?)", (ex_id, ref))
            for media in ex.get("media", []):
                con.execute("INSERT INTO media VALUES (?, ?, ?, ?, ?, ?)",
                            (ex_id, media["id"], media["kind"], media["path"],
                             int(bool(media.get("main"))), _j(media)))
            for lang in sorted(ds.translations):
                t = ds.translations[lang].get(ex_id)
                if t is None:
                    continue
                con.execute(
                    "INSERT INTO exercise_translation VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (ex_id, lang, t["name"], _j(t.get("aliases", [])), t.get("description"),
                     _j(t.get("instructions")), _j(t.get("tips")), _j(t.get("common_mistakes")),
                     t["status"], t.get("based_on")))
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()


# ---- catalog ---------------------------------------------------------------------------------
def _name(ds: Dataset, lang: str, kind: str, node_id: str) -> str:
    label = ds.labels.get(lang, {}).get(kind, {}).get(node_id)
    return label["name"] if label else node_id


def catalog(ds: Dataset, lang: str) -> str:
    """Markdown table of every exercise, generated from the data (docs/catalog/)."""
    ref = ds.reference_language
    title = {"fr": "Catalogue des exercices", "en": "Exercise catalog"}.get(lang, "Exercise catalog")
    headers = {
        "fr": ("Exercice", "Identifiant", "Catégories", "Équipement principal", "Muscles principaux",
               "Statut"),
        "en": ("Exercise", "Id", "Categories", "Primary equipment", "Primary muscles", "Status"),
    }.get(lang) or ("Exercise", "Id", "Categories", "Primary equipment", "Primary muscles", "Status")
    summary = {"fr": "{n} exercices — version {v} du jeu de données."}.get(
        lang, "{n} exercises — dataset version {v}.")
    lines = [
        f"# {title}",
        "",
        "<!-- Generated by `python -m edb.build --catalog` from data/ and i18n/ — do not edit. -->",
        "",
        summary.format(n=len(ds.exercises), v=ds.manifest.get("version")),
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "---|" * len(headers),
    ]
    rows = []
    for ex_id, ex in ds.exercises.items():
        text = ds.translations.get(lang, {}).get(ex_id) or ds.translations.get(ref, {}).get(ex_id, {})
        name = text.get("name", ex_id)
        if ex.get("deprecated"):
            name = f"~~{name}~~"
        rows.append((name.casefold(), "| " + " | ".join([
            name,
            f"`{ex_id}`",
            ", ".join(_name(ds, lang, "categories", c) for c in ex["categories"]),
            ", ".join(_name(ds, lang, "equipment", e["id"]) for e in ex["equipment"]
                      if e["role"] == "primary"),
            ", ".join(_name(ds, lang, "muscles", m) for m in ex["muscles"]["primary"]),
            ex["status"],
        ]) + " |"))
    lines += [row for _, row in sorted(rows)]
    return "\n".join(lines) + "\n"


def catalog_files(ds: Dataset) -> dict[str, str]:
    files = {}
    for lang in ds.manifest.get("languages", []):
        code = lang["code"]
        name = "CATALOG.md" if code == ds.reference_language else f"CATALOG.{code}.md"
        files[f"docs/catalog/{name}"] = catalog(ds, code)
    return files


# ---- entry point -----------------------------------------------------------------------------
def load_valid(root: Path) -> Dataset:
    ds = rules.run(load(root))
    errors = [i for i in ds.issues if i.level == "error"]
    if errors:
        raise BuildError("dataset has errors; run `python -m edb.validate`:\n"
                         + "\n".join(str(e) for e in errors[:20]))
    return ds


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root: Path, out: Path) -> list[Path]:
    ds = load_valid(root)
    out.mkdir(parents=True, exist_ok=True)
    json_path, sqlite_path = out / JSON_NAME, out / SQLITE_NAME
    write_json(to_document(ds), json_path)
    write_sqlite(ds, sqlite_path)
    sums = out / "SHA256SUMS"
    sums.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in (json_path, sqlite_path)))
    return [json_path, sqlite_path, sums]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edb.build", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=None, help="output directory (default: dist/)")
    parser.add_argument("--catalog", action="store_true", help="regenerate docs/catalog/")
    parser.add_argument("--check-catalog", action="store_true", help="fail if docs/catalog/ is stale")
    args = parser.parse_args(argv)
    try:
        if args.check_catalog or args.catalog:
            ds = load_valid(args.root)
            stale = []
            for rel, content in catalog_files(ds).items():
                path = args.root / rel
                if args.catalog:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content, encoding="utf-8")
                    print(f"wrote {rel}")
                elif not path.exists() or path.read_text(encoding="utf-8") != content:
                    stale.append(rel)
            if stale:
                print("out of date (run `python -m edb.build --catalog`): " + ", ".join(stale))
                return 1
            if args.check_catalog:
                print("catalog up to date")
                return 0
        for path in build(args.root, args.out or args.root / "dist"):
            print(f"wrote {path.relative_to(args.root) if path.is_relative_to(args.root) else path}")
    except BuildError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
