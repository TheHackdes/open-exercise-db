"""The explorer site is generated from the same document as the JSON/SQLite builds and is self-contained."""

import json
import re

import pytest

from edb import ROOT
from edb.build import load_valid, to_document
from edb.site import build_catalog, build_site


@pytest.fixture(scope="module")
def document():
    return to_document(load_valid(ROOT))


@pytest.fixture(scope="module")
def catalog(document):
    return build_catalog(document)


def test_catalog_matches_document(document, catalog):
    assert {e["id"] for e in catalog["exercises"]} == {e["id"] for e in document["exercises"]}
    assert catalog["version"] == document["version"]
    assert catalog["languages"] == ["en", "fr"]


def test_muscle_ancestors_cover_hierarchy(catalog):
    anc = catalog["muscle_ancestors"]["pectoralis_major_clavicular"]
    assert anc[0] == "pectoralis_major" and "chest" in anc and "trunk" in anc
    bench = next(e for e in catalog["exercises"] if e["id"] == "barbell-bench-press")
    assert {"pectoralis_major", "chest", "trunk"} <= set(bench["muscle_filter"]["primary"])
    assert "barbell" in bench["equipment_ids"]
    assert bench["equipment_categories"] == ["free_weight"]  # bench and rack are not the main equipment


def test_alternatives_are_filterable(catalog):
    dip = next(e for e in catalog["exercises"] if e["id"] == "dip")
    assert "parallel_bars" in dip["equipment_ids"]


def test_site_is_self_contained(tmp_path):
    build_site(ROOT, tmp_path)
    for rel in ("index.html", "data/catalog.json", "vendor/minisearch.js", "js/app.js", "css/style.css", ".nojekyll"):
        assert (tmp_path / rel).is_file(), rel
    assert not (tmp_path / "tests").exists()
    for page in [tmp_path / "index.html", *tmp_path.rglob("*.css"), *tmp_path.rglob("*.js")]:
        text = page.read_text(encoding="utf-8")
        # no CDN, no tracker: every src/href/import/url() is relative
        assert not re.search(r"""(src|href)=["']https?://(?!github\.com/TheHackdes)""", text), page
        assert not re.search(r"""(import\s.*from\s|url\()\s*["']?https?://""", text), page
    json.loads((tmp_path / "data/catalog.json").read_text(encoding="utf-8"))


def test_media_are_published_with_the_site(tmp_path, document):
    build_site(ROOT, tmp_path)
    for ex in document["exercises"]:
        for m in ex.get("media", []):
            for rel in [m["path"], *m.get("alternates", []), m.get("poster")]:
                if rel:
                    assert (tmp_path / rel).is_file(), rel
    catalog = json.loads((tmp_path / "data/catalog.json").read_text(encoding="utf-8"))
    bench = next(e for e in catalog["exercises"] if e["id"] == "barbell-bench-press")
    assert [m["angle"] for m in bench["media"]] == ["three_quarter", "top"]
