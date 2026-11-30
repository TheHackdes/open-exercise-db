"""Runs INSIDE Blender. Builds the scene described by a plan JSON (tools/edb/anim/plan.py) and renders PNG frames.

    blender -b --factory-startup -noaudio --python tools/blender/build_scene.py -- PLAN.json OUT_DIR VIEW [--frame N]

stdlib + bpy only: every decision is taken by the tested Python package; this file only instantiates the plan.
"""

import argparse
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("plan")
ap.add_argument("out")
ap.add_argument("view")
ap.add_argument("--frame", type=int)
ap.add_argument("--size", type=int)
args = ap.parse_args(argv)
with open(args.plan, encoding="utf-8") as fh:
    plan = json.load(fh)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
coll = scene.collection
COLOR = {k: (*v, 1.0) for k, v in plan["colors"].items()}


# ---------------------------------------------------------------- shared unit meshes
def unit_mesh(kind):
    name = f"unit_{kind}"
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    if kind == "cylinder" or kind.startswith("taper:"):   # radius 1 at z 0, radius k at z 1
        k = float(kind.split(":")[1]) if ":" in kind else 1.0
        bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=1, radius2=k, depth=1,
                              matrix=Matrix.Translation((0, 0, 0.5)))
    elif kind == "box":         # -0.5..0.5
        bmesh.ops.create_cube(bm, size=1)
    elif kind == "sphere":      # radius 1
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=1)
    elif kind == "belly":       # muscle belly spanning local y 0..1: full in the middle, tapering to rounded ends
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1)
        for v in bm.verts:
            y = max(-1.0, min(1.0, v.co.y))
            r = (1 - y * y) ** 0.5
            k = (r ** 0.55) / r if r > 1e-6 else 0.0      # fuller profile than an ellipse (spindle -> muscle)
            v.co.x, v.co.z = v.co.x * k, v.co.z * k
            v.co.y = (y + 1) / 2
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if kind != "box":
        for p in me.polygons:
            p.use_smooth = True
    return me


def new_obj(name, data=None, color=None):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    if color:
        ob.color = COLOR[color]
    return ob


# ---------------------------------------------------------------- armature, rest pose at the origin
arm = bpy.data.armatures.new("rig")
rig = new_obj("rig", arm)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for b in plan["bones"]:
    eb = arm.edit_bones.new(b["name"])
    eb.head, eb.tail, eb.roll = b["head"], b["tail"], 0.0
for b in plan["bones"]:
    if b["parent"]:
        arm.edit_bones[b["name"]].parent = arm.edit_bones[b["parent"]]
bpy.ops.object.mode_set(mode="OBJECT")
for pb in rig.pose.bones:
    pb.rotation_mode = "XYZ"


def bone_parent(ob, bone, world):
    """Parent `ob` to `bone` keeping `world` as its rest-pose world matrix (rig at the origin, unposed)."""
    b = arm.bones[bone]
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    ob.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
    ob.matrix_basis = world


# ---------------------------------------------------------------- body
for s in plan["segments"]:
    bone_parent(new_obj(f"seg_{s['bone']}", unit_mesh(s["shape"]), "body"), s["bone"], Matrix(s["matrix"]))
for n, j in enumerate(plan["joints"]):
    ob = new_obj(f"joint_{j['bone']}_{n}", unit_mesh("sphere"), "body")
    bone_parent(ob, j["bone"], Matrix.Translation(j["center"]) @ Matrix.Scale(j["radius"], 4))

# ---------------------------------------------------------------- muscles: bellies stretched towards their insertion
for b in plan["bellies"]:
    ins = new_obj(f"ins_{b['name']}")
    bone_parent(ins, b["to_bone"], Matrix.Translation(b["to_point"]))
    ob = new_obj(f"m_{b['name']}", unit_mesh("belly"), b["color"])
    bone_parent(ob, b["from_bone"], Matrix(b["matrix"]))
    st = ob.constraints.new("STRETCH_TO")
    st.target, st.rest_length, st.volume, st.keep_axis = ins, 1.0, "NO_VOLUME", "SWING_Y"
    ob["muscle"] = b["muscle"]
    ob.hide_render = b["hidden"]

# ---------------------------------------------------------------- IK targets (world) and poles (follow the body)
targets = {f"{f}.{s}": new_obj(f"tgt_{f}.{s}") for f in ("hands", "feet") for s in ("L", "R")}
poles = {}
for ch in plan["ik"]["chains"]:
    pole = new_obj(f"pole_{ch['pole']}")
    pole.parent = rig
    pole.location = ch["pole_rest"]
    poles[ch["pole"]] = pole
    c = rig.pose.bones[ch["bone"]].constraints.new("IK")
    c.target, c.pole_target, c.chain_count = targets[ch["target"]], pole, ch["chain"]
    c.pole_angle = math.radians(ch["pole_angle_deg"])
for bone in plan["ik"]["flat"]:   # keep the rest (standing) world orientation: feet flat on the floor
    side = bone[-1]
    ref = targets[f"feet.{side}"]
    ref.rotation_euler = arm.bones[bone].matrix_local.to_euler("XYZ")
    c = rig.pose.bones[bone].constraints.new("COPY_ROTATION")
    c.target, c.target_space, c.owner_space = ref, "WORLD", "WORLD"

# ---------------------------------------------------------------- props: a root empty animated per key, primitive parts
prop_roots = {}
for p in plan["props"]:
    root = new_obj(f"prop_{p['id']}")
    for part_i, part in enumerate(p["parts"]):
        ob = new_obj(f"{p['id']}_{part_i}", unit_mesh(part["shape"]), part["color"])
        ob.parent = root
        ob.matrix_basis = Matrix(part["matrix"])
    for k, origin in zip(plan["keys"], p["origins"], strict=True):
        root.location = origin
        root.keyframe_insert("location", frame=k["frame"])
    prop_roots[p["id"]] = root
if plan["hands_attach"]:
    grips = next(p for p in plan["props"] if p["id"] == plan["hands_attach"])
    for side in ("L", "R"):
        t = targets[f"hands.{side}"]
        t.parent = prop_roots[plan["hands_attach"]]
        t.location = grips["grips"][side]

# ---------------------------------------------------------------- animation keys
for k in plan["keys"]:
    f = k["frame"]
    rig.location = k["pelvis"]["loc"]
    rig.rotation_euler = [math.radians(a) for a in k["pelvis"]["rot"]]
    rig.keyframe_insert("location", frame=f)
    rig.keyframe_insert("rotation_euler", frame=f)
    for bone in ("spine", "chest"):
        pb = rig.pose.bones[bone]
        pb.rotation_euler = [math.radians(a / 2) for a in k["spine"]]
        pb.keyframe_insert("rotation_euler", frame=f)
    for field, objs in (("hands", targets), ("feet", targets), ("elbows", poles), ("knees", poles)):
        if field in k:
            for side in ("L", "R"):
                ob = objs[f"{field}.{side}"]
                ob.location = k[field][side]
                ob.keyframe_insert("location", frame=f)

# ---------------------------------------------------------------- floor, camera, render settings
if "floor" in COLOR:
    floor = new_obj("floor", unit_mesh("cylinder"), "floor")
    floor.matrix_basis = Matrix.Translation((0, 0, -0.004)) @ Matrix.Diagonal((1.6, 1.6, 0.004, 1))
cam = new_obj("cam", bpy.data.cameras.new("cam"))
view = plan["cameras"][args.view]
cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", view["ortho_scale"], 50
cam.matrix_world = Matrix(view["matrix"])
scene.camera = cam

r = scene.render
r.resolution_x = r.resolution_y = args.size or plan["size"]
r.resolution_percentage = 100
r.fps = plan["fps"]
r.film_transparent = True
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
scene.frame_start, scene.frame_end = 1, plan["frames"]
scene.view_settings.view_transform = "Standard"
if plan["engine"] == "cycles":
    r.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples = "CPU", 16
else:
    r.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    look = plan.get("shading", {})
    sh.light, sh.color_type = "STUDIO", "OBJECT"
    sh.studio_light = look.get("studio_light", "Default")
    sh.show_cavity, sh.cavity_type = True, look.get("cavity_type", "WORLD")
    sh.cavity_ridge_factor = look.get("cavity_ridge", 0.6)
    sh.cavity_valley_factor = look.get("cavity_valley", 1.2)
    sh.show_object_outline = look.get("outline", True)
    sh.object_outline_color = (0.16, 0.15, 0.13)
    sh.show_specular_highlight = look.get("specular", False)
    scene.display.render_aa = "16"

if args.frame:
    scene.frame_set(args.frame)
    r.filepath = f"{args.out}/{args.frame:04d}.png"
    bpy.ops.render.render(write_still=True)
else:
    r.filepath = f"{args.out}/"
    bpy.ops.render.render(animation=True)
n_bellies = sum(1 for o in scene.objects if "muscle" in o)
print("OEDB_DONE", json.dumps({"objects": len(scene.objects), "bellies": n_bellies}))
