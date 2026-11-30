import copy

import pytest

from edb.fingerprint import fingerprint
from edb.validate import validate

from conftest import BENCH, PUSH_UP, TEXT_EN, TEXT_FR, dump, variant, write_repo


def messages(ds, level="error"):
    return [str(i) for i in ds.issues if i.level == level]


def test_minimal_repo_is_valid(repo):
    ds = validate(repo)
    assert messages(ds) == []
    assert messages(ds, "warning") == []
    assert set(ds.exercises) == {"push-up", "barbell-bench-press"}


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"categories": ["nope"]}, "unknown category 'nope'"),
        ({"tracking": ["calories"]}, "unknown tracking value 'calories'"),
        ({"environment": ["moon"]}, "unknown environment 'moon'"),
        ({"equipment": [{"id": "anvil", "role": "primary"}]}, "unknown equipment 'anvil'"),
        ({"muscles": {"primary": ["biceps_brachii"], "secondary": [], "stabilizers": []}},
         "unknown muscle 'biceps_brachii'"),
        ({"references": ["nobody_2020"]}, "unknown reference 'nobody_2020'"),
        ({"variant_of": "push-up"}, "variant_of cannot point to the exercise itself"),
        ({"variant_of": "ghost"}, "unknown exercise (variant_of) 'ghost'"),
        ({"deprecated": {"since": "0.2.0", "reason": "dup", "replaced_by": "ghost"}},
         "unknown exercise (replaced_by) 'ghost'"),
    ],
)
def test_unknown_references(tmp_path, change, expected):
    write_repo(tmp_path, exercises=[variant(PUSH_UP, **change), BENCH])
    assert any(expected in m for m in messages(validate(tmp_path))), messages(validate(tmp_path))


def test_unknown_vocabulary_value(tmp_path):
    ex = copy.deepcopy(PUSH_UP)
    ex["biomechanics"]["movement_pattern"] = "teleport"
    write_repo(tmp_path, exercises=[ex, BENCH])
    assert any("unknown movement_pattern value 'teleport'" in m for m in messages(validate(tmp_path)))


def test_schema_error_reported_and_file_excluded(tmp_path):
    write_repo(tmp_path, exercises=[variant(PUSH_UP, status="ok"), BENCH])
    ds = validate(tmp_path)
    assert any("schema: status" in m for m in messages(ds))
    assert "push-up" not in ds.exercises


def test_id_must_match_file_name(tmp_path):
    write_repo(tmp_path)
    dump(tmp_path / "data/exercises/pushup.yaml", PUSH_UP)
    assert any("must match the file name" in m for m in messages(validate(tmp_path)))


def test_duplicate_yaml_key(tmp_path):
    write_repo(tmp_path)
    path = tmp_path / "data/exercises/push-up.yaml"
    path.write_text(path.read_text() + "status: validated\n")
    assert any("duplicate key 'status'" in m for m in messages(validate(tmp_path)))


def test_crlf_and_tabs(tmp_path):
    write_repo(tmp_path)
    path = tmp_path / "data/exercises/push-up.yaml"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert any("CRLF" in m for m in messages(validate(tmp_path)))


def test_yml_extension_rejected(tmp_path):
    write_repo(tmp_path)
    (tmp_path / "data/exercises/push-up.yaml").rename(tmp_path / "data/exercises/push-up.yml")
    msgs = messages(validate(tmp_path))
    assert any("unexpected file" in m for m in msgs)


def test_muscle_in_two_roles(tmp_path):
    ex = copy.deepcopy(PUSH_UP)
    ex["muscles"]["secondary"] = ["pectoralis_major_sternocostal"]
    write_repo(tmp_path, exercises=[ex, BENCH])
    assert any("is both primary and secondary" in m for m in messages(validate(tmp_path)))


def test_parent_and_child_listed(tmp_path):
    ex = copy.deepcopy(PUSH_UP)
    ex["muscles"]["secondary"] = ["triceps_brachii", "triceps_brachii_long_head"]
    write_repo(tmp_path, exercises=[ex, BENCH])
    assert any("is part of 'triceps_brachii'" in m for m in messages(validate(tmp_path)))


def test_group_only_allowed_for_stabilizers(tmp_path):
    ex = copy.deepcopy(PUSH_UP)
    ex["muscles"]["primary"] = ["chest"]
    write_repo(tmp_path, exercises=[ex, BENCH])
    assert any("is a group" in m for m in messages(validate(tmp_path)))


def test_region_never_allowed(tmp_path):
    ex = copy.deepcopy(PUSH_UP)
    ex["muscles"]["stabilizers"] = ["trunk"]
    write_repo(tmp_path, exercises=[ex, BENCH])
    assert any("is a region" in m for m in messages(validate(tmp_path)))


def test_equipment_needs_a_primary_and_no_duplicates(tmp_path):
    ex = variant(PUSH_UP, equipment=[{"id": "bodyweight", "role": "optional"},
                                     {"id": "bodyweight", "role": "optional"}])
    write_repo(tmp_path, exercises=[ex, BENCH])
    msgs = messages(validate(tmp_path))
    assert any("role: primary" in m for m in msgs)
    assert any("listed twice" in m for m in msgs)


def test_referenced_status_requires_references(tmp_path):
    write_repo(tmp_path, exercises=[variant(PUSH_UP, status="referenced"), BENCH])
    assert any("schema: references" in m or "schema: (root)" in m
               for m in messages(validate(tmp_path)))


def test_category_requiring_reference(tmp_path):
    write_repo(tmp_path, exercises=[variant(PUSH_UP, categories=["rehabilitation"]), BENCH])
    assert any("requires status: referenced" in m for m in messages(validate(tmp_path)))


def test_taxonomy_unknown_parent_and_bad_level(tmp_path):
    from conftest import MUSCLES

    muscles = [*MUSCLES, {"id": "deltoid", "level": "muscle", "parent": "nowhere"},
               {"id": "deltoid_anterior", "level": "portion", "parent": "chest"}]
    write_repo(tmp_path, muscles=muscles)
    msgs = messages(validate(tmp_path))
    assert any("unknown parent 'nowhere'" in m for m in msgs)
    assert any("parent of a portion must be a muscle" in m for m in msgs)


def test_taxonomy_cycle(tmp_path):
    categories = [{"id": "strength", "parent": "calisthenics"},
                  {"id": "calisthenics", "parent": "strength"},
                  {"id": "rehabilitation", "requires_reference": True}]
    write_repo(tmp_path, categories=categories)
    assert any("parent cycle" in m for m in messages(validate(tmp_path)))


def test_id_shared_between_taxonomies(tmp_path):
    from conftest import CATEGORIES

    write_repo(tmp_path, categories=[*CATEGORIES, {"id": "barbell"}])
    assert any("used in several taxonomies" in m for m in messages(validate(tmp_path)))


def test_missing_required_translation(tmp_path):
    write_repo(tmp_path, texts={"en": TEXT_EN, "fr": {"push-up": TEXT_FR["push-up"]}})
    assert any("missing fr translation" in m for m in messages(validate(tmp_path)))


def test_deprecated_exercise_needs_no_translation(tmp_path):
    old = variant(BENCH, deprecated={"since": "0.2.0", "reason": "merged", "replaced_by": "push-up"})
    write_repo(tmp_path, exercises=[PUSH_UP, old],
               texts={"en": TEXT_EN, "fr": {"push-up": TEXT_FR["push-up"]}})
    assert messages(validate(tmp_path)) == []


def test_orphan_translation(tmp_path):
    texts = {"en": {**TEXT_EN, "ghost": {"name": "Ghost", "instructions": ["x"],
                                         "status": "draft"}}, "fr": TEXT_FR}
    write_repo(tmp_path, texts=texts)
    assert any("translation of an unknown exercise" in m for m in messages(validate(tmp_path)))


def test_undeclared_language(tmp_path):
    de = {"push-up": {"name": "Liegestütz", "status": "draft"}}
    write_repo(tmp_path, texts={"en": TEXT_EN, "fr": TEXT_FR, "de": de})
    assert any("not declared" in m for m in messages(validate(tmp_path)))


def test_reference_language_needs_instructions(tmp_path):
    texts = {"en": {**TEXT_EN, "push-up": {"name": "Push-up", "status": "draft"}}, "fr": TEXT_FR}
    write_repo(tmp_path, texts=texts)
    assert any("must give instructions" in m for m in messages(validate(tmp_path)))


def test_stale_translation_is_a_warning(tmp_path):
    write_repo(tmp_path)
    fr = tmp_path / "i18n/fr/exercises/push-up.yaml"
    fr.write_text(fr.read_text().replace(fingerprint(TEXT_EN["push-up"]), "deadbeef"))
    ds = validate(tmp_path)
    assert messages(ds) == []
    assert any("changed since this translation" in m for m in messages(ds, "warning"))


def test_missing_based_on_is_a_warning(tmp_path):
    write_repo(tmp_path, stamp=False)
    assert any("no based_on" in m for m in messages(validate(tmp_path), "warning"))


def test_missing_taxonomy_label(tmp_path):
    write_repo(tmp_path)
    path = tmp_path / "i18n/fr/taxonomy/equipment.yaml"
    path.write_text("bodyweight:\n  name: Poids du corps\nbarbell:\n  name: Barre\n")
    assert any("missing label for 'bench_flat'" in m for m in messages(validate(tmp_path)))


def test_label_for_unknown_id(tmp_path):
    write_repo(tmp_path)
    path = tmp_path / "i18n/fr/taxonomy/equipment.yaml"
    path.write_text(path.read_text() + "anvil:\n  name: Enclume\n")
    assert any("label for unknown id 'anvil'" in m for m in messages(validate(tmp_path)))


def test_duplicate_names(tmp_path):
    texts = {"en": {**TEXT_EN, "barbell-bench-press": {
        "name": "Bench press", "aliases": ["press up"], "instructions": ["x"], "status": "draft"}},
        "fr": TEXT_FR}
    write_repo(tmp_path, texts=texts)
    assert any("already used by 'push-up'" in m or "already used by 'barbell-bench-press'" in m
               for m in messages(validate(tmp_path)))


def test_probable_duplicate_warning_and_variant_escape(tmp_path):
    twin = variant(PUSH_UP, id="push-up-copy")
    texts = {"en": {**TEXT_EN, "push-up-copy": {"name": "Copy", "instructions": ["x"],
                                                "status": "draft"}},
             "fr": {**TEXT_FR, "push-up-copy": {"name": "Copie", "status": "draft"}}}
    write_repo(tmp_path, exercises=[PUSH_UP, BENCH, twin], texts=texts)
    assert any("possible duplicate" in m for m in messages(validate(tmp_path), "warning"))
    write_repo(tmp_path, exercises=[PUSH_UP, BENCH, variant(twin, variant_of="push-up")],
               texts=texts)
    assert not any("possible duplicate" in m for m in messages(validate(tmp_path), "warning"))


def test_removed_id_against_baseline(tmp_path):
    from edb import rules
    from edb.dataset import load

    write_repo(tmp_path)
    ds = rules.run(load(tmp_path))
    rules.check_removed_ids(ds, {"exercises": {"push-up", "old-one"}, "muscles": set()})
    assert any("'old-one' existed in the baseline" in m for m in messages(ds))


MEDIA = {"id": "side", "kind": "animation", "path": "media/push-up/side.mp4", "license": "CC-BY-4.0",
         "author": "Open Exercise DB contributors", "poster": "media/push-up/side.webp",
         "alternates": ["media/push-up/side.webm"], "main": True, "angle": "side",
         "generated_by": {"tool": "blender", "version": "5.3.0"}}


def test_media_files_must_exist(tmp_path):
    write_repo(tmp_path, exercises=[variant(PUSH_UP, media=[MEDIA]), BENCH])
    errors = messages(validate(tmp_path))
    for path in ("media/push-up/side.mp4", "media/push-up/side.webp", "media/push-up/side.webm"):
        assert any(f"media file not found: {path}" in m for m in errors), errors
    for path in ("side.mp4", "side.webp", "side.webm"):
        (tmp_path / "media/push-up").mkdir(parents=True, exist_ok=True)
        (tmp_path / "media/push-up" / path).write_bytes(b"x")
    assert messages(validate(tmp_path)) == []


def test_media_ids_unique_and_single_main(tmp_path):
    second = {**MEDIA, "path": "media/push-up/side.mp4"}
    write_repo(tmp_path, exercises=[variant(PUSH_UP, media=[MEDIA, second]), BENCH])
    errors = messages(validate(tmp_path))
    assert any("duplicate media id 'side'" in m for m in errors)
    assert any("more than one main media" in m for m in errors)
