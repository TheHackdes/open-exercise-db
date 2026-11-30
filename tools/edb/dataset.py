"""Load the whole dataset from disk into memory, checking every file against its JSON Schema.

Files that fail to parse or to match their schema are reported as issues and left out of the
dataset, so that the cross-reference rules (rules.py) only ever see well-formed documents.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from . import ROOT, SCHEMA_DIR, yamlio

TAXONOMIES = ("muscles", "equipment", "categories")
LABEL_FILES = (*TAXONOMIES, "vocabularies")


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper()} {self.path}: {self.message}"


@dataclass
class Dataset:
    root: Path
    manifest: dict = field(default_factory=dict)
    exercises: dict[str, dict] = field(default_factory=dict)
    muscles: dict[str, dict] = field(default_factory=dict)
    equipment: dict[str, dict] = field(default_factory=dict)
    categories: dict[str, dict] = field(default_factory=dict)
    vocabularies: dict[str, dict[str, dict]] = field(default_factory=dict)
    references: dict[str, dict] = field(default_factory=dict)
    # lang -> exercise id -> translation
    translations: dict[str, dict[str, dict]] = field(default_factory=dict)
    # lang -> file name (muscles, equipment, categories, vocabularies) -> labels
    labels: dict[str, dict[str, dict]] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    # ---- helpers used by rules and builds -------------------------------------------------
    @property
    def reference_language(self) -> str:
        return self.manifest.get("reference_language", "en")

    @property
    def languages(self) -> list[dict]:
        return self.manifest.get("languages", [])

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def error(self, path: str, message: str) -> None:
        self.issues.append(Issue("error", path, message))

    def warning(self, path: str, message: str) -> None:
        self.issues.append(Issue("warning", path, message))


@cache
def _schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


@cache
def validator(name: str, definition: str | None = None) -> Draft202012Validator:
    schema = _schema(name)
    if definition:
        schema = {**schema, "$ref": f"#/$defs/{definition}"}
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _schema_errors(doc, name: str, definition: str | None = None) -> list[str]:
    errors = sorted(validator(name, definition).iter_errors(doc), key=lambda e: list(e.path))
    out = []
    for err in errors:
        where = "/".join(str(p) for p in err.absolute_path) or "(root)"
        out.append(f"{where}: {err.message}")
    return out


def _read(ds: Dataset, path: Path, schema: str, definition: str | None = None):
    """Read and schema-check one YAML file. Returns None (and records issues) when invalid."""
    rel = ds.rel(path)
    for problem in yamlio.hygiene_problems(path.read_bytes()):
        ds.error(rel, problem)
    try:
        doc = yamlio.read(path)
    except yamlio.YamlError as exc:
        ds.error(rel, f"invalid YAML: {exc}")
        return None
    errors = _schema_errors(doc, schema, definition)
    for message in errors:
        ds.error(rel, f"schema: {message}")
    return None if errors else doc


def _yaml_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    files = []
    for path in sorted(directory.iterdir()):
        if path.suffix == ".yml":
            continue  # reported by the caller
        if path.is_file() and path.suffix == ".yaml":
            files.append(path)
    return files


def _check_extensions(ds: Dataset, directory: Path) -> None:
    if directory.is_dir():
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix != ".yaml" and path.name != ".gitkeep":
                ds.error(ds.rel(path), "unexpected file: data files must use the .yaml extension")


def load(root: Path = ROOT) -> Dataset:
    root = Path(root)
    ds = Dataset(root=root)
    data = root / "data"

    manifest_path = data / "dataset.yaml"
    if not manifest_path.exists():
        ds.error("data/dataset.yaml", "missing dataset manifest")
    else:
        ds.manifest = _read(ds, manifest_path, "dataset") or {}

    for name in TAXONOMIES:
        path = data / "taxonomy" / f"{name}.yaml"
        if not path.exists():
            ds.error(ds.rel(path), "missing taxonomy file")
            continue
        entries = _read(ds, path, "taxonomy", name) or []
        target = getattr(ds, name)
        for entry in entries:
            if entry["id"] in target:
                ds.error(ds.rel(path), f"duplicate id {entry['id']!r}")
            target[entry["id"]] = entry

    vocab_path = data / "taxonomy" / "vocabularies.yaml"
    if not vocab_path.exists():
        ds.error(ds.rel(vocab_path), "missing vocabularies file")
    else:
        vocabularies = _read(ds, vocab_path, "taxonomy", "vocabularies") or {}
        for vocab, entries in vocabularies.items():
            ds.vocabularies[vocab] = {}
            for entry in entries:
                if entry["id"] in ds.vocabularies[vocab]:
                    ds.error(ds.rel(vocab_path), f"duplicate id {entry['id']!r} in {vocab}")
                ds.vocabularies[vocab][entry["id"]] = entry

    ref_path = data / "references.yaml"
    if ref_path.exists():
        for entry in _read(ds, ref_path, "references") or []:
            if entry["id"] in ds.references:
                ds.error(ds.rel(ref_path), f"duplicate id {entry['id']!r}")
            ds.references[entry["id"]] = entry

    ex_dir = data / "exercises"
    _check_extensions(ds, ex_dir)
    for path in _yaml_files(ex_dir):
        doc = _read(ds, path, "exercise")
        if doc is None:
            continue
        if doc["id"] != path.stem:
            ds.error(ds.rel(path), f"id {doc['id']!r} must match the file name {path.stem!r}")
            continue
        ds.exercises[doc["id"]] = doc

    i18n = root / "i18n"
    for lang_dir in sorted(p for p in i18n.iterdir() if p.is_dir()) if i18n.is_dir() else []:
        lang = lang_dir.name
        ds.translations[lang] = {}
        ds.labels[lang] = {}
        _check_extensions(ds, lang_dir / "exercises")
        for path in _yaml_files(lang_dir / "exercises"):
            doc = _read(ds, path, "translation")
            if doc is not None:
                ds.translations[lang][path.stem] = doc
        for name in LABEL_FILES:
            path = lang_dir / "taxonomy" / f"{name}.yaml"
            if path.exists():
                definition = "vocabulary_labels" if name == "vocabularies" else "labels"
                ds.labels[lang][name] = _read(ds, path, "taxonomy", definition) or {}
    return ds
