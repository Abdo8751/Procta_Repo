"""Phase 1 simulation code that runs without Webots: hall layout, projection geometry, and the
kinematic G1 behind RobotInterface (driven by a fake Supervisor)."""

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))

import hall_layout as H  # noqa: E402
from geometry import axis_angle_to_matrix, look_at, project, yaw_pitch_axis_angle  # noqa: E402
from robot_interface import MAX_SPEED, MAX_TURN, RobotInterface, UnitreeG1Real, WebotsG1  # noqa: E402


def test_thirty_unique_seats_in_five_rows_front_row_first():
    seats = H.seat_ids()
    assert len(seats) == len(set(seats)) == 30
    assert H.desk_xy("R1S1")[0] > H.desk_xy("R5S1")[0]            # row 1 nearest the front (+x)
    assert H.desk_xy("R1S1")[1] > H.desk_xy("R1S6")[1]            # S1 on the students' left (+y)
    assert all(H.X_MIN < H.desk_xy(s)[0] < H.X_MAX and H.Y_MIN < H.desk_xy(s)[1] < H.Y_MAX for s in seats)


def test_single_desks_with_1_25_m_gaps_and_symmetric_neighbours():
    for s in H.seat_ids():
        r, c = H.parse(s)
        right = H.neighbour(s, "right")
        if right:
            assert H.neighbour(right, "left") == s
            assert abs(H.desk_xy(s)[1] - H.desk_xy(right)[1] - H.DESK_W - 1.25) < 1e-9     # sideways gap
        if r < H.ROWS:
            behind = f"R{r + 1}S{c}"
            assert abs(H.desk_xy(s)[0] - H.desk_xy(behind)[0] - H.DESK_D - 1.25) < 1e-9    # front-back gap
    assert H.neighbour("R1S1", "left") is None and H.neighbour("R1S6", "right") is None


def test_every_gap_is_a_walkable_aisle_and_observation_points_keep_distance():
    for y in H.GAP_Y:                                               # centre line of each 1.25 m gap
        for x in (H.desk_xy("R1S1")[0], H.desk_xy("R5S1")[0]):
            assert H.min_student_distance(x, y) >= H.MIN_STUDENT_DIST
    for pid, (x, y, _) in H.OBSERVATION_POINTS.items():
        assert H.min_student_distance(x, y) >= H.MIN_STUDENT_DIST, pid
    assert H.min_student_distance(*H.ROBOT_START[:2]) >= H.MIN_STUDENT_DIST


def test_look_at_and_projection_put_the_target_in_the_image_centre():
    eye, tgt = (5.0, 1.5, 1.27), H.head_xyz("R3S2")
    rot = axis_angle_to_matrix(*look_at(eye, tgt))
    u, v, d = project(tgt, eye, rot, 960, 540, 1.204)
    assert abs(u - 480) < 1 and abs(v - 270) < 1 and abs(d - math.dist(eye, tgt)) < 1e-6
    # looking along -x (towards the back), -y is the camera's left -> smaller u; +y is image right
    u2, _, _ = project((tgt[0], tgt[1] - 0.5, tgt[2]), eye, rot, 960, 540, 1.204)
    assert u2 < u
    assert project((eye[0] + 1, eye[1], eye[2]), eye, rot, 960, 540, 1.204) is None   # behind


def test_yaw_pitch_rotation_looks_down_for_positive_pitch():
    m = axis_angle_to_matrix(*yaw_pitch_axis_angle(math.pi, 0.3))
    fwd = (m[0][0], m[1][0], m[2][0])
    assert fwd[0] < -0.9 and fwd[2] < -0.2


class _Field:
    def __init__(self, v):
        self.v = list(v)

    def getSFVec3f(self):
        return self.v

    def setSFVec3f(self, v):
        self.v = list(v)

    def getSFRotation(self):
        return self.v

    def setSFRotation(self, v):
        self.v = list(v)


class _Node:
    def __init__(self):
        self.f = {"translation": _Field([0, 0, 0.793]), "rotation": _Field([0, 0, 1, 0])}

    def getField(self, n):
        return self.f[n]


class _Dev:
    def __init__(self):
        self.pos = None

    def enable(self, ms):
        pass

    def setPosition(self, p):
        self.pos = p


class _FakeSupervisor:
    def __init__(self):
        self.t, self.node, self.devs = 0.0, _Node(), {}

    def getBasicTimeStep(self):
        return 32

    def getSelf(self):
        return self.node

    def getDevice(self, name):
        return self.devs.setdefault(name, _Dev())

    def getTime(self):
        return self.t

    def step(self, ms):
        self.t += ms / 1000
        return 0


def test_webots_g1_respects_speed_and_turn_limits_and_arrives():
    sup = _FakeSupervisor()
    g1 = WebotsG1(sup)
    assert isinstance(g1, RobotInterface)
    g1.move_to(3.0, 0.0, math.pi / 2)
    prev, t0 = g1.pose(), g1.time()
    while g1.is_moving() and g1.time() - t0 < 60:
        g1.step()
        x, y, yaw = g1.pose()
        dt = 0.032
        assert math.hypot(x - prev[0], y - prev[1]) <= MAX_SPEED * dt + 1e-9
        dyaw = (yaw - prev[2] + math.pi) % (2 * math.pi) - math.pi
        assert abs(dyaw) <= MAX_TURN * dt + 1e-9
        prev = (x, y, yaw)
    x, y, yaw = g1.pose()
    assert abs(x - 3) < 0.03 and abs(y) < 0.03 and abs(yaw - math.pi / 2) < 0.02
    assert 3.0 / MAX_SPEED <= g1.time() - t0 < 3.0 / MAX_SPEED + 6
    assert abs(g1.distance_walked - 3.0) < 0.05
    assert sup.node.f["translation"].v[:2] == [x, y]               # the Supervisor pose follows


def test_torso_turns_within_waist_limits_and_stop_halts():
    sup = _FakeSupervisor()
    g1 = WebotsG1(sup)
    g1.turn_torso(3.0)                                              # beyond the +-2.618 rad joint range
    for _ in range(200):
        g1.step()
    assert abs(g1.torso_yaw() - 2.618) < 1e-6
    assert sup.devs["waist_yaw_joint"].pos == g1.torso_yaw()
    g1.move_to(5, 5, 0)
    g1.step()
    g1.stop()
    p = g1.pose()
    g1.step()
    assert g1.pose()[:2] == p[:2] and not g1.is_moving()


def test_real_g1_is_a_documented_stub():
    try:
        UnitreeG1Real()
    except NotImplementedError as e:
        assert "SDK" in str(e)
    else:
        raise AssertionError("UnitreeG1Real must not pretend to work")
