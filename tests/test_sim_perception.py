"""Phase 2: sim_sensor noise model and the seat assignment of the yolo mode (no Webots needed)."""

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import hall_layout as H  # noqa: E402
from geometry import axis_angle_to_matrix, look_at, project  # noqa: E402
from perception import NoiseModel, Seen, SimSensor, assign_seats_by_projection, pair_id  # noqa: E402

NO_FP = dict(fp_rate_per_min=0.0)


def student(seat):
    x, y = H.student_xy(seat)
    return Seen("student", (x, y, 0.9))


def head(seat, yaw=0.0, pitch=0.3):
    return Seen("head", H.head_xyz(seat), (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))


def held(model, seat, dy=0.0, px=30):
    x, y = H.student_xy(seat)
    return Seen(model, (x + 0.35, y + dy, 0.9), size=(0.07, 0.15), size_px=(px, px))


def rate(sensor, seen, cam, key, n=400):
    hits = 0
    for i in range(n):
        hits += key in sensor(seen, cam, i * 0.064).signals
    return hits / n


FRONT_CAM = (H.FRONT_AISLE_X, H.GAP_Y[1], 1.27)                    # robot at the front, facing the students


def test_phone_detection_falls_with_distance_and_tiny_objects_are_never_seen():
    s = SimSensor(NoiseModel(**NO_FP), seed=1)
    near = rate(s, [student("R1S2"), held("phone", "R1S2")], FRONT_CAM, ("R1S2", "phone_in_hand"))
    far = rate(s, [student("R5S2"), held("phone", "R5S2")], FRONT_CAM, ("R5S2", "phone_in_hand"))
    tiny = rate(s, [student("R1S2"), held("phone", "R1S2", px=3)], FRONT_CAM, ("R1S2", "phone_in_hand"))
    assert near > 0.6 and far < 0.25 and near > far + 0.4
    assert tiny == 0.0


def test_hidden_objects_and_unseen_students_give_no_signal():
    s = SimSensor(NoiseModel(**NO_FP), seed=2)
    hidden = Seen("phone", held("phone", "R1S2").pos, size=(0.0001, 0.0001), size_px=(0, 0))   # scaled away
    assert rate(s, [student("R1S2"), hidden], FRONT_CAM, ("R1S2", "phone_in_hand")) == 0.0
    assert rate(s, [held("phone", "R1S2")], FRONT_CAM, ("R1S2", "phone_in_hand")) == 0.0       # student occluded


def test_head_turn_seen_from_the_front_but_not_from_behind():
    s = SimSensor(NoiseModel(**NO_FP), seed=3)
    turned = [student("R2S3"), head("R2S3", yaw=0.9)]
    assert rate(s, turned, FRONT_CAM, ("R2S3", "head_turned")) > 0.6
    back_cam = (H.BACK_AISLE_X, H.GAP_Y[1], 1.27)
    assert rate(s, turned, back_cam, ("R2S3", "head_turned")) == 0.0
    writing = [student("R2S3"), head("R2S3", yaw=0.0)]
    assert rate(s, writing, FRONT_CAM, ("R2S3", "head_turned")) < 0.02


def test_clock_look_is_signalled_without_context_and_only_noted_with_context():
    seat = "R3S1"
    hx, hy, hz = H.head_xyz(seat)
    cx, cy, cz = H.CLOCK_POS
    d = (cx - hx, cy - hy, cz - hz)
    n = math.sqrt(sum(c * c for c in d))
    seen = [student(seat), Seen("head", (hx, hy, hz), tuple(c / n for c in d))]
    side_cam = (H.FRONT_AISLE_X, H.SIDE_AISLE_Y[0], 1.27)       # front of the left side aisle: face visible
    plain = SimSensor(NoiseModel(**NO_FP), mode="improved", seed=4)
    ctx = SimSensor(NoiseModel(**NO_FP), mode="context", seed=4)
    assert rate(plain, seen, side_cam, (seat, "head_turned")) > 0.6
    assert rate(ctx, seen, side_cam, (seat, "head_turned")) == 0.0
    assert any(k == "allowed_look" for _, k, _ in ctx(seen, side_cam, 0.0).notes)
    assert rate(plain, seen, FRONT_CAM, (seat, "head_turned")) == 0.0   # face turned away from this camera


def test_calculator_is_sometimes_confused_with_a_phone():
    s = SimSensor(NoiseModel(calc_as_phone=0.3, object_miss_near=0.0, person_miss_near=0.0, **NO_FP), seed=5)
    r = rate(s, [student("R1S3"), held("calculator", "R1S3")], FRONT_CAM, ("R1S3", "phone_in_hand"), n=1000)
    assert 0.2 < r < 0.4
    s0 = SimSensor(NoiseModel(calc_as_phone=0.0, **NO_FP), mode="context", seed=5)
    assert rate(s0, [student("R1S3"), held("calculator", "R1S3")], FRONT_CAM, ("R1S3", "phone_in_hand")) == 0.0


def test_paper_between_two_seats_is_an_exchange_of_that_pair():
    s = SimSensor(NoiseModel(object_miss_near=0.0, person_miss_near=0.0, **NO_FP), seed=6)
    passer, right = "R1S2", H.neighbour("R1S2", "right")
    seen = [student(passer), student(right), held("paper", passer, dy=-1.0)]        # stretched towards S3
    res = s(seen, FRONT_CAM, 0.0)
    assert (pair_id(passer, right), "material_exchange") in res.signals
    own_desk = s([student(passer), held("paper", passer, dy=0.1)], FRONT_CAM, 0.1)
    assert not any(k[1] == "material_exchange" for k in own_desk.signals)


def test_paper_to_the_invigilator_is_authorised_in_context_mode_only():
    passer = "R1S1"
    px, py = H.student_xy(passer)
    paper = Seen("paper", (px + 0.6, py - 0.1, 1.0), size=(0.21, 0.3), size_px=(40, 40))
    inv = Seen("invigilator", (px + 1.1, py - 0.2, 1.2))
    kw = dict(object_miss_near=0.0, person_miss_near=0.0, **NO_FP)
    plain = SimSensor(NoiseModel(**kw), mode="improved", seed=7)(
        [student(passer), paper, inv], FRONT_CAM, 0.0)
    ctx = SimSensor(NoiseModel(**kw), mode="context", seed=7)(
        [student(passer), paper, inv], FRONT_CAM, 0.0)
    assert (pair_id(passer, "INV"), "material_exchange") in plain.signals
    assert not ctx.signals and any(k == "authorised_exchange" for _, k, _ in ctx.notes)


def test_false_positive_bursts_happen_at_roughly_the_configured_rate():
    s = SimSensor(NoiseModel(fp_rate_per_min=6.0, fp_mean_s=0.5, person_miss_near=0.0), seed=8, dt=0.064)
    starts, prev = 0, False
    n = 20000                                                     # ~21 min of frames
    for i in range(n):
        on = ("R1S2", "phone_in_hand") in s([student("R1S2")], FRONT_CAM, i * 0.064).signals
        starts += on and not prev
        prev = on
    minutes = n * 0.064 / 60
    assert 3.5 < starts / minutes < 8.0
    assert all(0.0 < c < 0.6 for c in s([student("R1S2")], FRONT_CAM, 0.0).signals.values())


def test_yolo_mode_seats_come_from_the_projected_head_positions():
    eye = (H.FRONT_AISLE_X, H.GAP_Y[1], 1.27)
    rot = axis_angle_to_matrix(*look_at(eye, (0.0, 2.0, 1.0)))
    wh, fov = (960, 540), 1.204
    persons = []
    for seat in ("R2S2", "R3S3"):
        u, v, d = project(H.head_xyz(seat), eye, rot, *wh, fov)
        persons.append({"box": [u - 40, v - 20, u + 40, v + 200], "conf": 0.8})
    persons.append({"box": [5, 5, 30, 60], "conf": 0.5})          # nobody's head: invigilator / unknown
    assert assign_seats_by_projection(persons, eye, rot, wh, fov) == ["R2S2", "R3S3", "INV"]


def test_tracked_head_direction_flickers_less_near_the_threshold():
    """A head turn just above the threshold: per-frame noise alone would switch the signal on and off;
    tracking (smoothing) keeps it on more steadily - fewer on/off switches."""
    def switches(smoothing):
        s = SimSensor(NoiseModel(head_smoothing=smoothing, **NO_FP, person_miss_near=0.0), seed=9)
        seen = [student("R2S3"), head("R2S3", yaw=0.55)]
        prev, n = None, 0
        for i in range(600):
            on = ("R2S3", "head_turned") in s(seen, FRONT_CAM, i * 0.064).signals
            n += prev is not None and on != prev
            prev = on
        return n
    assert switches(0.5) < switches(1.0)
