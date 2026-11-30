"""Smoke test of the real Blender render (skipped when Blender is not installed, e.g. in CI)."""

import json
import shutil
import subprocess

import pytest

from edb import ROOT
from edb.anim.plan import build_plan
from edb.anim.render import _clean_env
from edb.anim.spec import load_spec

BLENDER = shutil.which("blender")
FFMPEG = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(not (BLENDER and FFMPEG), reason="blender/ffmpeg not installed")


def test_one_frame_shows_the_character_and_the_primary_colour(tmp_path):
    plan = build_plan(ROOT, load_spec(ROOT, "barbell-bench-press"))
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    run = subprocess.run([BLENDER, "-b", "--factory-startup", "-noaudio", "--python",
                          str(ROOT / "tools/blender/build_scene.py"), "--", str(tmp_path / "plan.json"), str(tmp_path),
                          "top", "--frame", "41", "--size", "320"],
                         capture_output=True, text=True, timeout=300, env=_clean_env(BLENDER))
    assert "OEDB_DONE" in run.stdout, run.stdout[-2000:] + run.stderr[-2000:]
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(tmp_path / "0041.png"), "-f", "rawvideo",
                          "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
    px = [raw[i:i + 4] for i in range(0, len(raw), 4)]
    opaque = sum(1 for p in px if p[3] > 200)
    red = sum(1 for r, g, b, a in px if a > 200 and r > 170 and g < 110 and b < 100)
    assert opaque > 0.08 * len(px)   # character, bench and bar are in frame
    assert red > 40                  # the primary muscles (pectoralis major) are visible in red
