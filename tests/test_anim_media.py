from edb import yamlio
from edb.anim.media import media_entries, replace_media_block

SOURCE = """id: x
muscles:
  # a comment that must survive
  primary: [a]
media: []
references: []
modified: 2026-11-30
"""


def entries():
    return media_entries("x", ["three_quarter", "top"], main="three_quarter",
                         generated_by={"tool": "blender", "version": "5.3.0", "params": {"spec_hash": "ab"}})


def test_entries_shape():
    first, second = entries()
    assert first == {"id": "three-quarter", "kind": "animation", "path": "media/x/three-quarter.mp4",
                     "alternates": ["media/x/three-quarter.webm"], "poster": "media/x/three-quarter.webp",
                     "main": True, "angle": "three_quarter", "license": "CC-BY-4.0",
                     "author": "Open Exercise DB contributors",
                     "generated_by": {"tool": "blender", "version": "5.3.0", "params": {"spec_hash": "ab"}}}
    assert second["main"] is False and second["angle"] == "top"


def test_replace_keeps_comments_and_round_trips():
    out = replace_media_block(SOURCE, entries(), modified="2026-12-01")
    assert "# a comment that must survive" in out
    data = yamlio.loads(out)
    assert data["media"] == entries() and data["references"] == [] and data["modified"] == "2026-12-01"


def test_no_yaml_anchors():
    assert "&id" not in replace_media_block(SOURCE, entries(), modified="2026-12-01")


def test_replace_is_idempotent():
    once = replace_media_block(SOURCE, entries(), modified="2026-12-01")
    assert replace_media_block(once, entries(), modified="2026-12-01") == once
