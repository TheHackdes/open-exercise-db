"""Render pipeline: motion spec -> plan JSON -> Blender PNG frames -> MP4 / WebM / WebP -> exercise media metadata."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from edb.anim.media import media_entries, replace_media_block, slug
from edb.anim.model import load_model
from edb.anim.plan import MODEL_NAME, build_plan, reach_problems
from edb.anim.spec import SpecError, load_spec, motion_ids
from edb.build import load_valid

SCRIPT = "tools/blender/build_scene.py"


class RenderError(RuntimeError):
    pass


def _tool(name: str, env_var: str) -> str:
    path = os.environ.get(env_var) or shutil.which(name)
    if not path:
        raise RenderError(f"{name} not found (install it or set {env_var})")
    return path


def _clean_env(binary: str) -> dict:
    """Blender embeds its own Python: never leak the caller's Python environment into it."""
    return {"HOME": os.environ.get("HOME", "/tmp"), "PATH": f"{Path(binary).parent}:/usr/bin:/bin",
            "LANG": "C.UTF-8"}


def blender_version(blender: str) -> str:
    out = subprocess.run([blender, "--version"], capture_output=True, text=True, env=_clean_env(blender)).stdout
    match = re.search(r"Blender (\d+\.\d+\.\d+)", out)
    return match.group(1) if match else "unknown"


def check(root: Path) -> list[str]:
    """Problems that prevent rendering, plus warnings for media rendered from an older spec ('outdated')."""
    problems = []
    model = load_model(root)
    ds = load_valid(root)
    for ex_id in motion_ids(root):
        if ex_id not in ds.exercises:
            problems.append(f"{ex_id}: no such exercise in data/exercises/")
            continue
        try:
            spec = load_spec(root, ex_id)
            problems += [f"{ex_id}: {p}" for p in reach_problems(spec, model)]
            plan = build_plan(root, spec)
        except (SpecError, ValueError, KeyError) as exc:
            problems.append(f"{ex_id}: {exc}")
            continue
        done = [m for m in ds.exercises[ex_id].get("media", []) if m.get("generated_by", {}).get("model") == MODEL_NAME]
        if done and done[0]["generated_by"].get("params", {}).get("spec_hash") != plan["spec_hash"]:
            problems.append(f"WARNING {ex_id}: media are outdated (motion or muscles changed), re-render them")
    return problems


def _encode(ffmpeg: str, frames: Path, out_base: Path, fps: int, size: int, background: str, poster_frame: int):
    bg = f"color=c=0x{background.lstrip('#')}:s={size}x{size}:r={fps}"
    run = [ffmpeg, "-y", "-v", "error"]
    seq = ["-framerate", str(fps), "-i", str(frames / "%04d.png")]
    subprocess.run([*run, *seq, "-f", "lavfi", "-i", bg, "-filter_complex", "[1][0]overlay=shortest=1,format=yuv420p",
                    "-c:v", "libx264", "-crf", "24", "-preset", "slow", "-movflags", "+faststart", "-an",
                    f"{out_base}.mp4"], check=True)
    subprocess.run([*run, *seq, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "38",
                    "-row-mt", "1", "-an", f"{out_base}.webm"], check=True)
    subprocess.run([*run, "-i", str(frames / f"{poster_frame:04d}.png"), "-f", "lavfi", "-i", bg,
                    "-filter_complex", "[1][0]overlay=shortest=1", "-frames:v", "1", "-c:v", "libwebp",
                    "-quality", "85", f"{out_base}.webp"], check=True)


def render(root: Path, exercise_id: str, *, force: bool = False, size: int | None = None, log=print) -> list[Path]:
    blender = _tool("blender", "OEDB_BLENDER")
    ffmpeg = _tool("ffmpeg", "OEDB_FFMPEG")
    spec = load_spec(root, exercise_id)
    plan = build_plan(root, spec)
    if size:
        plan["size"] = size
    views = list(plan["cameras"])
    ex_file = root / "data" / "exercises" / f"{exercise_id}.yaml"
    current = load_valid(root).exercises[exercise_id].get("media", [])
    outputs = [root / "media" / exercise_id / f"{slug(v)}.{ext}" for v in views for ext in ("mp4", "webm", "webp")]
    if (not force and current and all(p.is_file() for p in outputs)
            and current[0].get("generated_by", {}).get("params", {}).get("spec_hash") == plan["spec_hash"]):
        log(f"{exercise_id}: up to date (spec_hash {plan['spec_hash']})")
        return outputs

    work = root / "build" / "anim" / exercise_id
    work.mkdir(parents=True, exist_ok=True)
    plan_path = work / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    poster_t = spec.get("poster_t", 0.5)
    poster_frame = min(plan["frames"], round(poster_t * plan["frames"]) + 1)
    out_dir = root / "media" / exercise_id
    out_dir.mkdir(parents=True, exist_ok=True)
    background = load_model(root).style["background"]
    for view in views:
        frames = work / view
        shutil.rmtree(frames, ignore_errors=True)
        log(f"{exercise_id}: rendering {view} ({plan['frames']} frames)…")
        run = subprocess.run([blender, "-b", "--factory-startup", "-noaudio", "--python", str(root / SCRIPT), "--",
                              str(plan_path), str(frames), view], capture_output=True, text=True,
                             env=_clean_env(blender))
        if "OEDB_DONE" not in run.stdout:
            raise RenderError(f"Blender failed for {exercise_id}/{view}:\n{run.stdout[-3000:]}\n{run.stderr[-3000:]}")
        _encode(ffmpeg, frames, out_dir / slug(view), plan["fps"], plan["size"], background, poster_frame)

    generated_by = {"tool": "blender", "version": blender_version(blender), "model": MODEL_NAME,
                    "rig": "animation/rig.yaml",
                    "params": {"spec": f"animation/motions/{exercise_id}.yaml", "spec_hash": plan["spec_hash"],
                               "engine": plan["engine"], "fps": plan["fps"], "size": plan["size"],
                               "duration_s": spec["duration_s"]}}
    text = ex_file.read_text(encoding="utf-8")
    ex_file.write_text(replace_media_block(text, media_entries(exercise_id, views, views[0], generated_by),
                                           modified=dt.date.today().isoformat()), encoding="utf-8")
    log(f"{exercise_id}: wrote {', '.join(p.relative_to(root).as_posix() for p in outputs)}")
    return outputs
