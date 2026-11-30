import math

import pytest

from edb.anim.geometry import (
    cross,
    cylinder_matrix,
    euler_xyz_deg,
    frame,
    length,
    look_at,
    mat3_vec,
    posed_upper,
    surface_point,
    to_world,
)


def close(a, b, tol=1e-6):
    return all(abs(x - y) < tol for x, y in zip(a, b, strict=True))


def test_euler_x_positive_leans_forward():
    # character faces -Y: +X rotation must bring 'up' towards -Y
    assert close(mat3_vec(euler_xyz_deg((90, 0, 0)), (0, 0, 1)), (0, -1, 0))


def test_supine_head_goes_to_plus_y_and_faces_up():
    r = euler_xyz_deg((-90, 0, 0))
    assert close(mat3_vec(r, (0, 0, 1)), (0, 1, 0))
    assert close(mat3_vec(r, (0, -1, 0)), (0, 0, 1))


def test_frame_is_orthonormal_right_handed():
    lat, front, axis = frame((0.03, 0.03, -0.29))
    for v in (lat, front, axis):
        assert abs(length(v) - 1) < 1e-9
    assert close(cross(lat, front), axis)


def test_surface_point_front_and_lateral():
    head, tail = (0, 0, 0), (0, 0, 1)
    assert close(surface_point(head, tail, 0.5, 0, rx=0.2, ry=0.1), (0, -0.1, 0.5))    # front = -Y
    assert close(surface_point(head, tail, 0.5, 90, rx=0.2, ry=0.1), (0.2, 0, 0.5))    # lateral = +X (left side)
    assert close(surface_point(head, tail, 0.5, 180, rx=0.2, ry=0.1), (0, 0.1, 0.5))   # back


def test_cylinder_matrix_maps_unit_axis():
    m = cylinder_matrix((1, 2, 3), (1, 2, 5), 0.5)
    assert close([m[0][3], m[1][3], m[2][3]], (1, 2, 3))
    assert close([m[0][2], m[1][2], m[2][2]], (0, 0, 2))


def test_posed_upper_flexion_moves_shoulder_forward():
    moved = posed_upper((0.19, 0.01, 0.47), (0, 0, 0.12), (0, 0, 0.30), (40, 0, 0))
    assert moved[1] < 0.01 - 0.1 and moved[2] < 0.47


def test_to_world_applies_pelvis():
    assert close(to_world((0, 0, 1), (1, 2, 3), (-90, 0, 0)), (1, 3, 3))


def test_look_at_camera_minus_z_points_to_target():
    m = look_at((3, 0, 1), (0, 0, 1))
    assert close([-m[0][2], -m[1][2], -m[2][2]], (-1, 0, 0))
    assert m[2][1] > 0.99  # camera up = world Z


def test_zero_vector_rejected():
    with pytest.raises(ValueError):
        frame((0, 0, 0))
    assert math.isclose(length((3, 4, 0)), 5)


def test_mirror_matrix_maps_points_to_their_mirror():
    from edb.anim.geometry import mirror_matrix
    m = [[0.1, 0.02, 0.0, 0.3], [0.0, 0.2, 0.01, 0.1], [0.03, 0.0, 0.05, 0.9], [0, 0, 0, 1]]
    mm = mirror_matrix(m)
    p = (0.5, -0.2, 0.7)
    q = [sum(m[i][k] * v for k, v in enumerate((*p, 1.0))) for i in range(3)]
    qm = [sum(mm[i][k] * v for k, v in enumerate((-p[0], p[1], p[2], 1.0))) for i in range(3)]
    assert close(qm, (-q[0], q[1], q[2]))
