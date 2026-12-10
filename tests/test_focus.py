"""Focus mode (live tracker): calibration, small-step following, patrol, release (no robot)."""
import time

import cv2
import numpy as np
import pytest

from procta_yanshee import focus
from procta_yanshee.config import RobotSettings, ScanSettings
from procta_yanshee.detector import Observation
from procta_yanshee.head import PATROL_STEP_DEG, HeadScanner
from procta_yanshee.yanshee_link import FakeLink

W, H = 640, 480
PX_PER_DEG = 9.0  # simulated lens: ~71 deg field of view (the real robot measured 71)
RS = RobotSettings(neck_runtime_ms=200, settle_s=0.0)


class PanCamera:
    """A wide textured 'room'; the visible window moves with the neck angle like a real head turn."""

    def __init__(self, link, sign):
        rng = np.random.default_rng(1)
        room = cv2.GaussianBlur(rng.random((H, 3000)).astype(np.float32), (0, 0), 4)
        self.room = cv2.cvtColor((room * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        self.link, self.sign = link, sign

    def left_edge(self, angle):
        return 1200 + self.sign * (angle - 90) * PX_PER_DEG

    def frame(self):
        x0 = int(round(self.left_edge(self.link.neck)))
        return self.room[:, x0:x0 + W].copy()


def wait_servo():
    time.sleep(0.03)  # servo commands run in a worker thread


@pytest.mark.parametrize("sign", [+1, -1])  # works whichever way NeckLR turns the head
def test_follows_student_in_small_steps_until_centred(monkeypatch, tmp_path, sign):
    monkeypatch.setattr(focus.time, "sleep", lambda s: None)
    link = FakeLink(RS)
    cam = PanCamera(link, sign)
    calib = focus.calibrate(link, cam.frame, RS, save_dir=tmp_path)
    assert abs(calib["fov_deg"] - W / PX_PER_DEG) < 3

    hs = HeadScanner(link, ScanSettings(mode="focus", views=[60, 90, 120], dwell_s=1.0), RS)
    hs.start(); wait_servo()
    ctl = focus.FocusController(calib["deg_per_px"])
    room_x = cam.left_edge(90) + 90               # student near the LEFT edge of the picture
    now, steps, angles = 100.0, 0, [link.neck]
    for _ in range(40):
        x = room_x - cam.left_edge(link.neck)     # where the student is in the picture right now
        ob = Observation((0, 7), np.array([x - 50, 150, x + 50, 400.0]), True, True, None)
        hs.moving_until = 0.0                     # simulated time: the previous step has settled
        ctl.update(now, (H, W), [ob], False, lambda k: True, hs)
        wait_servo()
        if link.neck != angles[-1]:
            angles.append(link.neck)
        now += 0.2
    x_end = room_x - cam.left_edge(link.neck)
    assert abs(x_end - W / 2) <= focus.DEADBAND * W + 5, (angles, x_end)    # centred
    steps = np.diff(angles)
    assert len(steps) >= 3, angles                                           # several small steps...
    assert max(abs(steps)) <= focus.MAX_STEP_DEG + 0.5, angles               # ...none bigger than MAX_STEP
    assert ctl.active and hs.tracking and list(ctl.targets) == [(0, 7)]


def test_calibrate_refuses_when_image_does_not_move(monkeypatch, tmp_path):
    monkeypatch.setattr(focus.time, "sleep", lambda s: None)
    still = np.full((H, W, 3), 100, np.uint8)
    with pytest.raises(RuntimeError, match="hardly moved"):
        focus.calibrate(FakeLink(RS), lambda: still, RS, save_dir=tmp_path)


def test_crop_contains_the_whole_person_and_zooms():
    box = np.array([300, 200, 360, 300.0])            # small (far away) student
    x0, y0, x1, y1 = focus.crop_around(box, W, H, zoom=2.0)
    assert (x1 - x0, y1 - y0) == (W // 2, H // 2)     # 2x zoom
    assert x0 <= 300 and x1 >= 360 and y0 <= 200 and y1 >= 300
    big = np.array([100, 20, 560, 470.0])             # student close to the robot: never cut off
    x0, y0, x1, y1 = focus.crop_around(big, W, H, zoom=2.0)
    assert x0 <= 100 and x1 >= 560 and y0 <= 20 and y1 >= 470


class FakeScanner:
    def __init__(self):
        self.tracking, self.nudges = False, []

    def nudge(self, d, now):
        self.nudges.append(d)


def ob(key=(0, 1), near=True, x=320):
    return Observation(key, np.array([x - 40, 100, x + 40, 300.0]), near, near, None)


def test_lock_on_needs_3_frames_then_releases_when_activity_ends():
    ctl, sc = focus.FocusController(-0.11), FakeScanner()
    assert ctl.update(0.0, (H, W), [ob()], False, lambda k: False, sc) is None
    assert ctl.update(0.1, (H, W), [ob(near=False)], False, lambda k: False, sc) is None  # broken run
    assert ctl.update(0.2, (H, W), [ob()], False, lambda k: False, sc) is None
    assert ctl.update(0.3, (H, W), [ob()], False, lambda k: False, sc) is None
    assert ctl.update(0.4, (H, W), [ob()], False, lambda k: False, sc) == "TRACK +id1 (phone)"
    assert sc.tracking
    t = 0.5
    while t < 3.5:                                   # phone still in hand: keep following
        assert ctl.update(t, (H, W), [ob()], False, lambda k: False, sc) is None
        t += 0.1
    msg = None
    while msg is None and t < 20:                    # phone put away
        msg = ctl.update(t, (H, W), [ob(near=False)], False, lambda k: False, sc)
        t += 0.1
    assert msg == "TRACK end (activity ended)" and not sc.tracking
    assert focus.MIN_TRACK_S <= t <= 3.5 + focus.RELEASE_S + 0.3


def test_lock_on_from_verifier_suspicion_and_lost_student():
    ctl, sc = focus.FocusController(-0.11), FakeScanner()
    for t in (0.0, 0.1):
        ctl.update(t, (H, W), [ob((0, 5), near=False)], False, lambda k: k == (0, 5), sc)
    assert ctl.update(0.2, (H, W), [ob((0, 5), near=False)], False, lambda k: k == (0, 5), sc) \
        == "TRACK +id5 (suspicious)"
    msg = None
    t = 0.3
    while msg is None and t < 10:                    # student disappears
        msg = ctl.update(t, (H, W), [], False, lambda k: True, sc)
        t += 0.1
    assert msg == "TRACK end (students lost)"


def test_patrol_moves_in_small_steps_and_stops_while_tracking():
    link = FakeLink(RS)
    hs = HeadScanner(link, ScanSettings(mode="focus", views=[60, 90, 120], dwell_s=1.0), RS)
    assert hs.n_trackers == 1 and hs.angle == 90
    hs.start(); wait_servo()
    angles = []
    now = hs.next_step_t
    for _ in range(20):
        hs.moving_until = 0.0
        hs.update(now); wait_servo()
        angles.append(link.neck)
        now = hs.next_step_t
    assert all(abs(d) == PATROL_STEP_DEG for d in np.diff([90] + angles)), angles
    assert min(angles) >= 60 and max(angles) <= 120 and 60 in angles and 120 in angles  # turns at the ends
    hs.tracking = True
    before = link.neck
    hs.moving_until = 0.0
    hs.update(now + 10); wait_servo()
    assert link.neck == before                       # no patrol while following a student
    for _ in range(20):                              # following never goes beyond patrol range +- 15
        hs.moving_until = 0.0
        hs.nudge(-8, now); wait_servo()
    assert link.neck == 60 - 15


def test_other_modes_unchanged():
    hs = HeadScanner(FakeLink(RS), ScanSettings(mode="sweep", views=[60, 90, 120]), RS)
    assert hs.n_trackers == 3 and hs.angle == 60 and not hs.tracking


def test_follows_a_group_and_others_can_join():
    ctl, sc = focus.FocusController(-0.11), FakeScanner()
    a, b = ob((0, 1), x=100), ob((0, 2), near=False, x=250)
    for t in (0.0, 0.1, 0.2):                        # student 1: phone in hand -> followed
        msg = ctl.update(t, (H, W), [a, b], False, lambda k: False, sc)
    assert msg == "TRACK +id1 (phone)" and list(ctl.targets) == [(0, 1)]
    for t in (0.3, 0.4, 0.5):                        # student 2 becomes suspicious too -> joins
        msg = ctl.update(t, (H, W), [a, b], False, lambda k: k == (0, 2), sc)
    assert msg == "TRACK +id2 (suspicious)" and set(ctl.targets) == {(0, 1), (0, 2)}
    gx0, _, gx1, _ = ctl.group_box                   # the head aims at the middle of BOTH
    assert (gx0, gx1) == (60, 290)
    expected = max(-focus.MAX_STEP_DEG, min(focus.MAX_STEP_DEG, (W / 2 - 175) * -0.11 * focus.GAIN))
    assert sc.nudges and abs(sc.nudges[-1] - expected) < 1e-9
    t = 0.6
    while t < 4.0:                                   # student 1 stops, 2 still suspicious: keep following
        assert ctl.update(t, (H, W), [ob((0, 1), near=False, x=100), b], False, lambda k: k == (0, 2), sc) is None
        t += 0.1
    assert ctl.active


def test_no_jitter_single_frame_offsets_do_not_move_the_head():
    ctl, sc = focus.FocusController(-0.11), FakeScanner()
    for t in (0.0, 0.1, 0.2):
        ctl.update(t, (H, W), [ob(x=320)], False, lambda k: False, sc)   # locked on, centred
    sc.nudges.clear()
    ctl.update(0.3, (H, W), [ob(x=150)], False, lambda k: False, sc)    # one off-centre frame
    assert sc.nudges == []
    ctl.update(0.4, (H, W), [ob(x=320)], False, lambda k: False, sc)
    ctl.update(0.5, (H, W), [ob(x=150)], False, lambda k: False, sc)
    ctl.update(0.6, (H, W), [ob(x=150)], False, lambda k: False, sc)    # two in a row -> move
    assert len(sc.nudges) == 1


def test_detector_runs_phone_model_on_a_crop_around_every_person():
    from procta_yanshee.config import DetectionSettings
    from procta_yanshee.detector import Detector

    class Res:
        def __init__(self, xyxy, ids=None, kps=None):
            class T:
                def __init__(s, a): s.a = np.asarray(a, float)
                def cpu(s): return s
                def numpy(s): return s.a
                def __len__(s): return len(s.a)
            self.boxes = type("B", (), {"xyxy": T(xyxy), "id": T(ids) if ids is not None else None,
                                        "__len__": lambda s: len(xyxy)})()
            self.keypoints = type("K", (), {"xy": T(kps), "conf": T(np.ones(kps.shape[:2]))})() if kps is not None else None

    seen = []

    class Phone:
        def predict(self, imgs, **kw):
            imgs = imgs if isinstance(imgs, list) else [imgs]
            seen.extend(i.shape[:2] for i in imgs)
            return [Res(np.array([[10, 10, 30, 40.0]])) for _ in imgs]   # a phone in every crop

    people = np.array([[50, 100, 150, 400.0], [400, 120, 500, 420.0]])
    kps = np.zeros((2, 17, 2))

    class Pose:
        def track(self, frame, **kw):
            return [Res(people, ids=[1, 2], kps=kps)]

    d = object.__new__(Detector)
    d.s, d.person_crops, d.phone_model, d.pose_models = DetectionSettings(), True, Phone(), [Pose()]
    obs, phones = d(np.zeros((H, W, 3), np.uint8), 0)
    assert seen[0] == (H, W)                                     # whole frame first (as before) ...
    assert len(seen) == 3 and all(w <= W // 2 + 1 for _, w in seen[1:])   # ... plus a zoom crop per person
    crops = [focus.crop_around(b, W, H, 2.0) for b in people]
    assert phones.tolist() == [[10, 10, 30, 40]] + [[c[0] + 10, c[1] + 10, c[0] + 30, c[1] + 40] for c in crops]
    assert len(obs) == 2

    seen.clear()                                                 # without person crops: unchanged
    d.person_crops = False
    obs, phones = d(np.zeros((H, W, 3), np.uint8), 0)
    assert seen == [(H, W)] and phones.tolist() == [[10, 10, 30, 40]]
