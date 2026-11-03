"""Small 3D helpers shared by the world builder, the controllers and the perception code.

Webots camera convention (R2022+): the camera looks along its local +x axis, +y is image left,
+z is image up. A world point P projects with p = R^T (P - C) to
    u = cx - f * p_y / p_x,   v = cy - f * p_z / p_x,   f = (W / 2) / tan(fov / 2).
"""

import math


def look_at(eye, target):
    """Axis-angle (x, y, z, angle) of a frame at eye whose +x looks at target, +z up."""
    m = look_at_matrix(eye, target)
    return matrix_to_axis_angle(m)


def look_at_matrix(eye, target):
    f = _norm([t - e for t, e in zip(target, eye)])
    left = _norm([-f[1], f[0], 0.0])
    up = _cross(f, left)
    return [[f[0], left[0], up[0]], [f[1], left[1], up[1]], [f[2], left[2], up[2]]]


def yaw_pitch_axis_angle(yaw, pitch):
    """Rotation Rz(yaw) * Ry(pitch); positive pitch looks down."""
    return look_at((0, 0, 0), (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))


def matrix_to_axis_angle(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    ang = math.acos(max(-1.0, min(1.0, (tr - 1) / 2)))
    if ang < 1e-9:
        return (0.0, 0.0, 1.0, 0.0)
    ax = [m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1]]
    n = math.sqrt(sum(c * c for c in ax))
    if n < 1e-9:                                  # angle ~ pi: axis from the diagonal
        ax = [math.sqrt(max(0.0, (m[i][i] + 1) / 2)) for i in range(3)]
        for i, j in ((1, 0), (2, 0)):
            if m[i][j] < 0:
                ax[i] = -ax[i]
        n = math.sqrt(sum(c * c for c in ax))
    return (ax[0] / n, ax[1] / n, ax[2] / n, ang)


def axis_angle_to_matrix(x, y, z, a):
    c, s, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
            [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]


def rows(flat9):
    """Webots getOrientation() (row-major list of 9) -> 3x3 nested list."""
    return [list(flat9[0:3]), list(flat9[3:6]), list(flat9[6:9])]


def to_camera(point, cam_pos, cam_rot):
    """World point -> camera frame (x forward, y left, z up)."""
    d = [point[i] - cam_pos[i] for i in range(3)]
    return [sum(cam_rot[r][c] * d[r] for r in range(3)) for c in range(3)]


def project(point, cam_pos, cam_rot, width, height, fov):
    """-> (u, v, depth) in pixels, or None if the point is behind the camera."""
    p = to_camera(point, cam_pos, cam_rot)
    if p[0] <= 0.05:
        return None
    f = (width / 2) / math.tan(fov / 2)
    return width / 2 - f * p[1] / p[0], height / 2 - f * p[2] / p[0], p[0]


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
