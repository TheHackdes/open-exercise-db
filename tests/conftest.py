"""Test helpers: build a tiny, valid dataset in a temporary directory, then break it on purpose."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

MANIFEST = {
    "name": "Test DB",
    "version": "0.1.0",
    "schema_version": 1,
    "license": "CC-BY-4.0",
    "attribution": "test",
    "reference_language": "en",
    "languages": [{"code": "en", "required": True}, {"code": "fr", "required": True}],
}
MUSCLES = [
    {"id": "trunk", "level": "region"},
    {"id": "upper_limb", "level": "region"},
    {"id": "chest", "level": "group", "parent": "trunk"},
    {"id": "abdominals", "level": "group", "parent": "trunk"},
    {"id": "upper_arm_posterior", "level": "group", "parent": "upper_limb"},
    {"id": "pectoralis_major", "level": "muscle", "parent": "chest"},
    {"id": "pectoralis_major_sternocostal", "level": "portion", "parent": "pectoralis_major"},
    {"id": "pectoralis_major_clavicular", "level": "portion", "parent": "pectoralis_major"},
    {"id": "rectus_abdominis", "level": "muscle", "parent": "abdominals"},
    {"id": "triceps_brachii", "level": "muscle", "parent": "upper_arm_posterior"},
    {"id": "triceps_brachii_long_head", "level": "portion", "parent": "triceps_brachii"},
]
EQUIPMENT = [
    {"id": "bodyweight", "category": "bodyweight"},
    {"id": "barbell", "category": "free_weight"},
    {"id": "bench_flat", "category": "support"},
]
CATEGORIES = [
    {"id": "strength"},
    {"id": "calisthenics", "parent": "strength"},
    {"id": "rehabilitation", "requires_reference": True},
]
VOCAB_IDS = {
    "movement_pattern": ["horizontal_push", "anti_extension"],
    "force": ["push", "static"],
    "mechanics": ["compound", "isolation"],
    "laterality": ["bilateral", "unilateral"],
    "kinetic_chain": ["open", "closed"],
    "resistance": ["external_load", "bodyweight"],
    "contraction": ["concentric", "eccentric", "isometric"],
    "plane": ["sagittal"],
    "body_position": ["supine", "prone"],
    "joint": ["shoulder", "elbow"],
    "environment": ["floor"],
    "tracking": ["reps", "weight", "duration"],
}
REFERENCES = [{"id": "neumann_2017", "type": "book", "citation": "Neumann DA. Kinesiology. 2017."}]
PUSH_UP = {
    "id": "push-up",
    "status": "proposed",
    "categories": ["calisthenics"],
    "difficulty": "beginner",
    "tracking": ["reps"],
    "biomechanics": {
        "movement_pattern": "horizontal_push",
        "force": "push",
        "mechanics": "compound",
        "laterality": "bilateral",
        "kinetic_chain": "closed",
        "resistance": "bodyweight",
        "contraction": ["concentric", "eccentric"],
        "planes": ["sagittal"],
        "body_position": "prone",
        "joints": ["shoulder", "elbow"],
    },
    "equipment": [{"id": "bodyweight", "role": "primary"}],
    "environment": ["floor"],
    "muscles": {
        "primary": ["pectoralis_major_sternocostal"],
        "secondary": ["triceps_brachii"],
        "stabilizers": ["abdominals"],
    },
    "variant_of": None,
    "media": [],
    "references": [],
    "deprecated": None,
    "created": "2026-11-30",
    "modified": "2026-11-30",
}
BENCH = {
    **copy.deepcopy(PUSH_UP),
    "id": "barbell-bench-press",
    "categories": ["strength"],
    "tracking": ["reps", "weight"],
    "equipment": [{"id": "barbell", "role": "primary"}, {"id": "bench_flat", "role": "secondary"}],
    "environment": [],
}
BENCH["biomechanics"] = {**PUSH_UP["biomechanics"], "kinetic_chain": "open",
                         "resistance": "external_load", "body_position": "supine"}
TEXT_EN = {
    "push-up": {"name": "Push-up", "aliases": ["Press-up"], "instructions": ["Lower, then push."],
                "status": "draft"},
    "barbell-bench-press": {"name": "Barbell bench press", "instructions": ["Lower, press."],
                            "status": "draft"},
}
TEXT_FR = {
    "push-up": {"name": "Pompe", "status": "draft"},
    "barbell-bench-press": {"name": "Développé couché à la barre", "status": "draft"},
}


def _labels(ids):
    return {i: {"name": i.replace("_", " ")} for i in ids}


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def write_repo(root: Path, exercises=None, texts=None, **overrides) -> Path:
    """Write a complete minimal dataset. Pass overrides to replace any part."""
    from edb.fingerprint import fingerprint

    exercises = exercises if exercises is not None else [PUSH_UP, BENCH]
    texts = texts if texts is not None else {"en": TEXT_EN, "fr": TEXT_FR}
    muscles = overrides.get("muscles", MUSCLES)
    equipment = overrides.get("equipment", EQUIPMENT)
    categories = overrides.get("categories", CATEGORIES)
    vocab_ids = overrides.get("vocab_ids", VOCAB_IDS)
    dump(root / "data/dataset.yaml", overrides.get("manifest", MANIFEST))
    dump(root / "data/taxonomy/muscles.yaml", muscles)
    dump(root / "data/taxonomy/equipment.yaml", equipment)
    dump(root / "data/taxonomy/categories.yaml", categories)
    dump(root / "data/taxonomy/vocabularies.yaml",
         {k: [{"id": i} for i in v] for k, v in vocab_ids.items()})
    dump(root / "data/references.yaml", REFERENCES)
    for ex in exercises:
        dump(root / f"data/exercises/{ex['id']}.yaml", ex)
    for lang, by_id in texts.items():
        for ex_id, text in by_id.items():
            text = dict(text)
            if lang != "en" and ex_id in texts.get("en", {}) and "stamp" not in overrides:
                text.setdefault("based_on", fingerprint(texts["en"][ex_id]))
            dump(root / f"i18n/{lang}/exercises/{ex_id}.yaml", text)
        if overrides.get("labels", True):
            dump(root / f"i18n/{lang}/taxonomy/muscles.yaml", _labels(m["id"] for m in muscles))
            dump(root / f"i18n/{lang}/taxonomy/equipment.yaml",
                 _labels(e["id"] for e in equipment))
            dump(root / f"i18n/{lang}/taxonomy/categories.yaml",
                 _labels(c["id"] for c in categories))
            dump(root / f"i18n/{lang}/taxonomy/vocabularies.yaml",
                 {k: _labels(v) for k, v in vocab_ids.items()})
    return root


@pytest.fixture
def repo(tmp_path):
    return write_repo(tmp_path)


def variant(base: dict, **changes) -> dict:
    out = copy.deepcopy(base)
    out.update(changes)
    return out
