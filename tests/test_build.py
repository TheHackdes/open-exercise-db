"""The JSON and SQLite outputs must describe exactly the same data, and builds must be reproducible."""

import json
import sqlite3

import pytest

from edb import ROOT
from edb.build import JSON_NAME, SQLITE_NAME, BuildError, build, catalog_files, load_valid

from conftest import write_repo


@pytest.fixture(params=["fixture", "repository"])
def built(request, tmp_path):
    root = write_repo(tmp_path / "src") if request.param == "fixture" else ROOT
    out = tmp_path / "dist"
    build(root, out)
    doc = json.loads((out / JSON_NAME).read_text(encoding="utf-8"))
    con = sqlite3.connect(out / SQLITE_NAME)
    yield doc, con, out
    con.close()


def test_same_exercises(built):
    doc, con, _ = built
    assert {e["id"] for e in doc["exercises"]} == {r[0] for r in con.execute("SELECT id FROM exercise")}


def test_same_muscle_roles(built):
    doc, con, _ = built
    from_json = {
        (e["id"], m, role.rstrip("s") if role == "stabilizers" else role)
        for e in doc["exercises"]
        for role in ("primary", "secondary", "stabilizers")
        for m in e["muscles"][role]
    }
    from_sql = set(con.execute("SELECT exercise_id, muscle_id, role FROM exercise_muscle"))
    assert from_json == from_sql


def test_same_equipment(built):
    doc, con, _ = built
    from_json = {(e["id"], i["id"], i["role"]) for e in doc["exercises"] for i in e["equipment"]}
    from_sql = set(con.execute("SELECT exercise_id, equipment_id, role FROM exercise_equipment"))
    assert from_json == from_sql


def test_same_translated_names(built):
    doc, con, _ = built
    from_json = {(e["id"], lang, t["name"]) for e in doc["exercises"] for lang, t in e["i18n"].items()}
    from_sql = set(con.execute("SELECT exercise_id, lang, name FROM exercise_translation"))
    assert from_json == from_sql


def test_schema_version_and_closure(built):
    doc, con, _ = built
    assert con.execute("PRAGMA user_version").fetchone()[0] == doc["schema_version"]
    pairs = set(con.execute("SELECT ancestor_id, descendant_id FROM muscle_closure"))
    assert ("trunk", "pectoralis_major_sternocostal") in pairs
    assert ("chest", "chest") in pairs
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []


def test_sums_match(built):
    import hashlib

    _, _, out = built
    for line in (out / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest


def test_build_is_reproducible(tmp_path):
    build(ROOT, tmp_path / "a")
    build(ROOT, tmp_path / "b")
    for name in (JSON_NAME, SQLITE_NAME):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name


def test_build_refuses_invalid_data(tmp_path):
    from conftest import PUSH_UP, variant

    write_repo(tmp_path, exercises=[variant(PUSH_UP, categories=["nope"])])
    with pytest.raises(BuildError):
        build(tmp_path, tmp_path / "dist")


def test_catalog_is_up_to_date():
    files = catalog_files(load_valid(ROOT))
    for rel, content in files.items():
        assert (ROOT / rel).read_text(encoding="utf-8") == content, f"{rel}: run python -m edb.build --catalog"
