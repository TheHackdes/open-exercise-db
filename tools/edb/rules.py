"""Cross-file validation rules.

Each rule receives a loaded Dataset and records issues on it. Errors block a merge; warnings are
shown in CI but do not fail it (unless `--strict`). Keep one rule per concern so that every rule
has its own test in tests/test_rules.py.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable

from .dataset import TAXONOMIES, Dataset
from .fingerprint import fingerprint

ROLES = ("primary", "secondary", "stabilizers")
PLACEHOLDER = re.compile(r"\bTODO\b|À COMPLÉTER")
LEVEL_PARENT = {"region": None, "group": "region", "muscle": "group", "portion": "muscle"}
# Vocabulary used by each single-valued / multi-valued biomechanics field.
BIOMECHANICS_VOCAB = {
    "movement_pattern": "movement_pattern",
    "force": "force",
    "mechanics": "mechanics",
    "laterality": "laterality",
    "kinetic_chain": "kinetic_chain",
    "resistance": "resistance",
    "contraction": "contraction",
    "planes": "plane",
    "body_position": "body_position",
    "joints": "joint",
}


def ex_path(exercise_id: str) -> str:
    return f"data/exercises/{exercise_id}.yaml"


def tr_path(lang: str, exercise_id: str) -> str:
    return f"i18n/{lang}/exercises/{exercise_id}.yaml"


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def ancestors(taxonomy: dict[str, dict], node_id: str) -> list[str]:
    """Parents of node_id from nearest to farthest (stops on cycles or unknown parents)."""
    out: list[str] = []
    current = taxonomy.get(node_id, {}).get("parent")
    while current and current in taxonomy and current not in out and current != node_id:
        out.append(current)
        current = taxonomy[current].get("parent")
    return out


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    without_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", without_marks)


# ---- taxonomies ------------------------------------------------------------------------------
def check_taxonomy_tree(ds: Dataset) -> None:
    for name in (*TAXONOMIES,):
        taxonomy = getattr(ds, name)
        path = f"data/taxonomy/{name}.yaml"
        for node_id, node in taxonomy.items():
            parent = node.get("parent")
            if parent is None:
                continue
            if parent not in taxonomy:
                ds.error(path, f"{node_id}: unknown parent {parent!r}")
                continue
            # cycle detection
            seen = {node_id}
            current = parent
            while current:
                if current in seen:
                    ds.error(path, f"{node_id}: parent cycle through {current!r}")
                    break
                seen.add(current)
                current = taxonomy.get(current, {}).get("parent")
    for vocab, entries in ds.vocabularies.items():
        for entry_id, entry in entries.items():
            parent = entry.get("parent")
            if parent and parent not in entries:
                ds.error("data/taxonomy/vocabularies.yaml", f"{vocab}.{entry_id}: unknown parent")


def check_muscle_levels(ds: Dataset) -> None:
    path = "data/taxonomy/muscles.yaml"
    for muscle_id, muscle in ds.muscles.items():
        expected = LEVEL_PARENT[muscle["level"]]
        parent = muscle.get("parent")
        if expected is None:
            if parent:
                ds.error(path, f"{muscle_id}: a region cannot have a parent")
            continue
        if not parent:
            ds.error(path, f"{muscle_id}: a {muscle['level']} needs a parent ({expected})")
        elif parent in ds.muscles and ds.muscles[parent]["level"] != expected:
            ds.error(
                path,
                f"{muscle_id}: parent of a {muscle['level']} must be a {expected}, "
                f"{parent!r} is a {ds.muscles[parent]['level']}",
            )


def check_unique_ids_across_taxonomies(ds: Dataset) -> None:
    """A taxonomy id must not mean two things (e.g. `rope` as both equipment and category)."""
    owners: dict[str, list[str]] = defaultdict(list)
    for name in TAXONOMIES:
        for node_id in getattr(ds, name):
            owners[node_id].append(name)
    for node_id, names in sorted(owners.items()):
        if len(names) > 1:
            ds.error("data/taxonomy", f"id {node_id!r} is used in several taxonomies: {names}")


# ---- exercises -------------------------------------------------------------------------------
def check_exercise_references(ds: Dataset) -> None:
    for ex_id, ex in ds.exercises.items():
        path = ex_path(ex_id)

        def need(value: str, known: Iterable[str], what: str, path: str = path) -> None:
            if value not in known:
                ds.error(path, f"unknown {what} {value!r}")

        for category in ex["categories"]:
            need(category, ds.categories, "category")
        for value in ex["tracking"]:
            need(value, ds.vocabularies.get("tracking", {}), "tracking value")
        for field_name, vocab in BIOMECHANICS_VOCAB.items():
            for value in _as_list(ex["biomechanics"].get(field_name)):
                need(value, ds.vocabularies.get(vocab, {}), f"{vocab} value")
        for value in ex.get("environment", []):
            need(value, ds.vocabularies.get("environment", {}), "environment")
        for item in ex["equipment"]:
            need(item["id"], ds.equipment, "equipment")
            for alternative in item.get("alternatives", []):
                need(alternative, ds.equipment, "equipment")
        for role in ROLES:
            for muscle in ex["muscles"][role]:
                need(muscle, ds.muscles, "muscle")
        for ref in ex.get("references", []):
            need(ref, ds.references, "reference")
        variant_of = ex.get("variant_of")
        if variant_of:
            if variant_of == ex_id:
                ds.error(path, "variant_of cannot point to the exercise itself")
            else:
                need(variant_of, ds.exercises, "exercise (variant_of)")
        deprecated = ex.get("deprecated") or {}
        replaced_by = deprecated.get("replaced_by")
        if replaced_by:
            need(replaced_by, ds.exercises, "exercise (replaced_by)")
            if replaced_by in ds.exercises and ds.exercises[replaced_by].get("deprecated"):
                ds.warning(path, f"replaced_by points to {replaced_by!r}, which is deprecated too")


def check_equipment_entries(ds: Dataset) -> None:
    for ex_id, ex in ds.exercises.items():
        ids = [item["id"] for item in ex["equipment"]]
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            ds.error(ex_path(ex_id), f"equipment {dup!r} listed twice")
        if not any(item["role"] == "primary" for item in ex["equipment"]):
            ds.error(ex_path(ex_id), "at least one equipment entry must have role: primary")


def check_muscle_roles(ds: Dataset) -> None:
    for ex_id, ex in ds.exercises.items():
        path = ex_path(ex_id)
        role_of: dict[str, str] = {}
        for role in ROLES:
            for muscle in ex["muscles"][role]:
                if muscle in role_of:
                    ds.error(path, f"muscle {muscle!r} is both {role_of[muscle]} and {role}")
                role_of[muscle] = role
                level = ds.muscles.get(muscle, {}).get("level")
                if level == "region":
                    ds.error(path, f"{muscle!r} is a region; cite a muscle, portion or group")
                elif level == "group" and role != "stabilizers":
                    ds.error(
                        path,
                        f"{role} muscle {muscle!r} is a group; cite a muscle or a portion "
                        "(groups are only allowed for stabilizers)",
                    )
        for muscle in role_of:
            for parent in ancestors(ds.muscles, muscle):
                if parent in role_of:
                    ds.error(
                        path,
                        f"{muscle!r} ({role_of[muscle]}) is part of {parent!r} ({role_of[parent]}); "
                        "list either the whole muscle or its parts, not both",
                    )


def check_status_and_references(ds: Dataset) -> None:
    for ex_id, ex in ds.exercises.items():
        for category in ex["categories"]:
            needs_ref = ds.categories.get(category, {}).get("requires_reference")
            if needs_ref and ex["status"] != "referenced":
                ds.error(
                    ex_path(ex_id),
                    f"category {category!r} requires status: referenced (with references)",
                )


# ---- translations ----------------------------------------------------------------------------
def check_languages(ds: Dataset) -> None:
    declared = {lang["code"] for lang in ds.languages}
    if ds.manifest and ds.reference_language not in declared:
        ds.error("data/dataset.yaml", "reference_language must be listed in languages")
    for lang in ds.languages:
        fallback = lang.get("fallback")
        if fallback and fallback not in declared:
            ds.error("data/dataset.yaml", f"{lang['code']}: unknown fallback {fallback!r}")
    for lang in ds.translations:
        if lang not in declared:
            ds.error(f"i18n/{lang}", f"language {lang!r} is not declared in data/dataset.yaml")


def check_translation_coverage(ds: Dataset) -> None:
    ref = ds.reference_language
    for lang in ds.languages:
        code = lang["code"]
        texts = ds.translations.get(code, {})
        for ex_id, ex in ds.exercises.items():
            if ex.get("deprecated"):
                continue
            if ex_id not in texts:
                if lang["required"] or code == ref:
                    ds.error(tr_path(code, ex_id), f"missing {code} translation")
        for ex_id in texts:
            if ex_id not in ds.exercises:
                ds.error(tr_path(code, ex_id), "translation of an unknown exercise")
    for ex_id, text in ds.translations.get(ref, {}).items():
        if "instructions" not in text:
            ds.error(tr_path(ref, ex_id), f"the reference language ({ref}) must give instructions")
        if "based_on" in text:
            ds.error(tr_path(ref, ex_id), "based_on is only for translations, not for the reference")


def check_translation_freshness(ds: Dataset) -> None:
    ref = ds.reference_language
    reference_texts = ds.translations.get(ref, {})
    for lang, texts in ds.translations.items():
        if lang == ref:
            continue
        for ex_id, text in texts.items():
            if ex_id not in reference_texts:
                continue
            current = fingerprint(reference_texts[ex_id])
            based_on = text.get("based_on")
            if based_on is None:
                ds.warning(tr_path(lang, ex_id), "no based_on: run `python -m edb.stamp` once synced")
            elif based_on != current:
                ds.warning(
                    tr_path(lang, ex_id),
                    f"the {ref} text changed since this translation (based_on {based_on}, "
                    f"now {current}); review it, then run `python -m edb.stamp {lang} {ex_id}`",
                )


def check_taxonomy_labels(ds: Dataset) -> None:
    for lang in ds.languages:
        code = lang["code"]
        labels = ds.labels.get(code, {})
        must_cover = lang["required"] or code == ds.reference_language
        for name in TAXONOMIES:
            known = getattr(ds, name)
            path = f"i18n/{code}/taxonomy/{name}.yaml"
            given = labels.get(name, {})
            for key in given:
                if key not in known:
                    ds.error(path, f"label for unknown id {key!r}")
            if must_cover:
                for key in known:
                    if key not in given:
                        ds.error(path, f"missing label for {key!r}")
        path = f"i18n/{code}/taxonomy/vocabularies.yaml"
        given_vocab = labels.get("vocabularies", {})
        for vocab, entries in given_vocab.items():
            if vocab not in ds.vocabularies:
                ds.error(path, f"unknown vocabulary {vocab!r}")
                continue
            for key in entries:
                if key not in ds.vocabularies[vocab]:
                    ds.error(path, f"{vocab}: label for unknown id {key!r}")
        if must_cover:
            for vocab, entries in ds.vocabularies.items():
                for key in entries:
                    if key not in given_vocab.get(vocab, {}):
                        ds.error(path, f"{vocab}: missing label for {key!r}")


# ---- duplicates ------------------------------------------------------------------------------
def check_duplicate_names(ds: Dataset) -> None:
    for lang, texts in ds.translations.items():
        owner: dict[str, str] = {}
        for ex_id in sorted(texts):
            text = texts[ex_id]
            for label in {text["name"], *text.get("aliases", [])}:
                key = normalize(label)
                if not key:
                    continue
                other = owner.get(key)
                if other and other != ex_id:
                    ds.error(
                        tr_path(lang, ex_id),
                        f"name or alias {label!r} is already used by {other!r}",
                    )
                owner.setdefault(key, ex_id)


def _signature(ex: dict) -> tuple:
    primary_equipment = frozenset(i["id"] for i in ex["equipment"] if i["role"] == "primary")
    bio = ex["biomechanics"]
    return (
        primary_equipment,
        frozenset(ex["muscles"]["primary"]),
        bio["movement_pattern"],
        bio["laterality"],
        bio.get("body_position"),
    )


def check_probable_duplicates(ds: Dataset) -> None:
    by_signature: dict[tuple, list[str]] = defaultdict(list)
    for ex_id, ex in ds.exercises.items():
        if not ex.get("deprecated"):
            by_signature[_signature(ex)].append(ex_id)
    for ids in by_signature.values():
        if len(ids) > 1:
            linked = {ds.exercises[i].get("variant_of") for i in ids} & set(ids)
            if linked:
                continue  # declared variants of each other
            for ex_id in ids[1:]:
                ds.warning(
                    ex_path(ex_id),
                    f"possible duplicate of {ids[0]!r} (same primary equipment, primary muscles, "
                    "movement pattern, laterality and position); use variant_of if intended",
                )


def check_placeholders(ds: Dataset) -> None:
    """Texts generated by `python -m edb.new` must be completed before merging."""
    for lang, texts in ds.translations.items():
        for ex_id, text in texts.items():
            values = [text.get("name"), text.get("description"), *text.get("instructions", []),
                      *text.get("tips", []), *text.get("common_mistakes", [])]
            if any(v and PLACEHOLDER.search(v) for v in values):
                ds.error(tr_path(lang, ex_id), "placeholder text left (TODO / À COMPLÉTER)")


def check_media(ds: Dataset) -> None:
    """Media entries point to files of the repository; ids are unique and at most one is the main media."""
    for ex_id, ex in ds.exercises.items():
        media = ex.get("media") or []
        seen: set[str] = set()
        for m in media:
            if m["id"] in seen:
                ds.error(ex_path(ex_id), f"duplicate media id {m['id']!r}")
            seen.add(m["id"])
            for path in [m["path"], *m.get("alternates", []), *([m["poster"]] if m.get("poster") else [])]:
                if ".." in path.split("/") or not (ds.root / path).is_file():
                    ds.error(ex_path(ex_id), f"media file not found: {path}")
        if sum(1 for m in media if m.get("main")) > 1:
            ds.error(ex_path(ex_id), "more than one main media")


RULES: tuple[Callable[[Dataset], None], ...] = (
    check_taxonomy_tree,
    check_muscle_levels,
    check_unique_ids_across_taxonomies,
    check_exercise_references,
    check_equipment_entries,
    check_muscle_roles,
    check_status_and_references,
    check_languages,
    check_translation_coverage,
    check_translation_freshness,
    check_taxonomy_labels,
    check_duplicate_names,
    check_probable_duplicates,
    check_placeholders,
    check_media,
)


def run(ds: Dataset) -> Dataset:
    for rule in RULES:
        rule(ds)
    return ds


def check_removed_ids(ds: Dataset, baseline: dict[str, set[str]]) -> None:
    """Ids published in a previous release must never disappear (deprecate them instead)."""
    current = {
        "exercises": set(ds.exercises),
        "muscles": set(ds.muscles),
        "equipment": set(ds.equipment),
        "categories": set(ds.categories),
    }
    for kind, old_ids in baseline.items():
        for removed in sorted(old_ids - current.get(kind, set())):
            ds.error(
                f"{kind}",
                f"id {removed!r} existed in the baseline release and was removed; "
                "ids are permanent, mark it deprecated instead",
            )
