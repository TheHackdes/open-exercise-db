"""Tiny 3D helpers without numpy. Vectors are tuples; 3x3/4x4 matrices are lists of rows.

Conventions (shared with animation/rig.yaml): metres, Z up, the character faces -Y, its LEFT side is +X,
Euler angles in degrees in Blender's 'XYZ' order (R = Rz @ Ry @ Rx).
"""

from __future__ import annotations

import math

Vec = tuple[float, ...]
# bone-local -> armature axes for a vertical bone with roll 0 (Blender: X=+X, Y=bone axis=+Z, Z=-Y)
_B = [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]]


def add(a, b) -> Vec:
    return tuple(x + y for x, y in zip(a, b, strict=True))


def sub(a, b) -> Vec:
    return tuple(x - y for x, y in zip(a, b, strict=True))


def mul(a, k: float) -> Vec:
    return tuple(x * k for x in a)


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a) -> float:
    return math.sqrt(dot(a, a))


def normalize(a) -> Vec:
    n = length(a)
    if n < 1e-9:
        raise ValueError("zero-length vector")
    return mul(a, 1.0 / n)


def mirror_x(p) -> Vec:
    return (-p[0], *p[1:])


def mat3_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat3_vec(m, v) -> Vec:
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def transpose(m):
    return [list(r) for r in zip(*m, strict=True)]


def euler_xyz_deg(rot):
    """Blender 'XYZ' Euler in degrees: R = Rz @ Ry @ Rx."""
    x, y, z = (math.radians(a) for a in rot)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return mat3_mul(rz, mat3_mul(ry, rx))


def mat4(cols, origin):
    """4x4 matrix (rows) whose first three columns are `cols` and translation is `origin`."""
    c0, c1, c2 = cols
    return [[c0[0], c1[0], c2[0], origin[0]], [c0[1], c1[1], c2[1], origin[1]],
            [c0[2], c1[2], c2[2], origin[2]], [0.0, 0.0, 0.0, 1.0]]


def frame(axis):
    """Right-handed orthonormal (lateral, front, axis) for a segment along `axis` (front = character's -Y)."""
    a = normalize(axis)
    ref = (0.0, -1.0, 0.0)
    f = sub(ref, mul(a, dot(ref, a)))
    if length(f) < 0.3:  # segment almost along Y (feet): use 'up' as the reference
        ref = (0.0, 0.0, 1.0)
        f = sub(ref, mul(a, dot(ref, a)))
    f = normalize(f)
    return normalize(cross(f, a)), f, a


def surface_point(head, tail, t, around_deg, rx, ry, depth=1.0) -> Vec:
    """Point on the elliptic surface of a segment, authored for the LEFT side (lateral = +X).
    t: 0 at head .. 1 at tail; around: 0 front, 90 lateral, 180 back, 270 medial; depth 1 = on the surface."""
    lat, f, _ = frame(sub(tail, head))
    if lat[0] < 0:
        lat = mul(lat, -1)
    ang = math.radians(around_deg)
    p = add(head, mul(sub(tail, head), t))
    p = add(p, mul(f, math.cos(ang) * ry * depth))
    return add(p, mul(lat, math.sin(ang) * rx * depth))


def segment_matrix(head, tail, rx, ry):
    """Maps the unit cylinder (radius 1, z 0..1) onto an elliptic segment from head to tail."""
    lat, f, _ = frame(sub(tail, head))
    return mat4((mul(lat, rx), mul(f, ry), sub(tail, head)), head)


def cylinder_matrix(p0, p1, radius):
    return segment_matrix(p0, p1, radius, radius)


def box_matrix(center, size, rot=(0, 0, 0)):
    """Maps the unit cube (-0.5..0.5) to a box of `size` rotated by Euler `rot` around `center`."""
    r = euler_xyz_deg(rot)
    return mat4([mul((r[0][i], r[1][i], r[2][i]), size[i]) for i in range(3)], center)


def sphere_matrix(center, radii):
    rx, ry, rz = radii if isinstance(radii, (list, tuple)) else (radii, radii, radii)
    return mat4(((rx, 0, 0), (0, ry, 0), (0, 0, rz)), center)


def pose_rot(local_euler):
    """Rotation, in armature space, of a vertical bone posed with a local Euler (x flexion, y twist, z side)."""
    return mat3_mul(_B, mat3_mul(euler_xyz_deg(local_euler), transpose(_B)))


def posed_upper(p, spine_head, chest_head, spine_euler) -> Vec:
    """Armature-space position of a point carried by the chest after bending spine+chest (half each)."""
    r = pose_rot(tuple(v / 2 for v in spine_euler))
    inner = add(sub(chest_head, spine_head), mat3_vec(r, sub(p, chest_head)))
    return add(spine_head, mat3_vec(r, inner))


def to_world(p, loc, rot) -> Vec:
    """Armature space -> world, the armature object carrying the pelvis transform."""
    return add(loc, mat3_vec(euler_xyz_deg(rot), p))


def mirror_matrix(m):
    """Mirror image (x -> -x) of an affine 4x4 transform, keeping a positive determinant: S @ M @ S."""
    out = [row[:] for row in m]
    for j in range(4):
        out[0][j] = -out[0][j]
    for i in range(4):
        out[i][0] = -out[i][0]
    return out


def look_at(eye, target, up=(0.0, 0.0, 1.0)):
    """Camera matrix: local -Z looks at target, local +Y is as close as possible to `up`."""
    z = normalize(sub(eye, target))
    x = normalize(cross(up, z))
    y = cross(z, x)
    return mat4((x, y, z), eye)
