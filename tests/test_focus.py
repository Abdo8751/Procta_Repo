"""Focus mode: calibration, aiming, zoom, trigger and head behaviour (simulated camera, no robot)."""
import cv2
import numpy as np
import pytest

from procta_yanshee import focus
from procta_yanshee.config import RobotSettings, ScanSettings
from procta_yanshee.detector import Observation
from procta_yanshee.head import FOCUS_MIN_S, HeadScanner
from procta_yanshee.yanshee_link import FakeLink

W, H = 640, 480
PX_PER_DEG = 9.0  # simulated lens: ~71 deg field of view


class PanCamera:
    """A wide textured 'room'; the visible window moves with the neck angle like a real head turn."""

    def __init__(self, link, sign):
        rng = np.random.default_rng(1)
        room = cv2.GaussianBlur(rng.random((H, 3000)).astype(np.float32), (0, 0), 4)
        self.room = cv2.cvtColor((room * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        self.link, self.sign = link, sign

    def left_edge(self, angle):
        return int(round(1200 + self.sign * (angle - 90) * PX_PER_DEG))

    def frame(self):
        x0 = self.left_edge(self.link.neck)
        return self.room[:, x0:x0 + W].copy()


RS = RobotSettings(neck_runtime_ms=200, settle_s=0.0)


@pytest.mark.parametrize("sign", [+1, -1])  # works whichever way NeckLR turns the head
def test_calibrate_then_aim_centres_the_target(monkeypatch, tmp_path, sign):
    monkeypatch.setattr(focus.time, "sleep", lambda s: None)
    link = FakeLink(RS)
    cam = PanCamera(link, sign)
    calib = focus.calibrate(link, cam.frame, RS, save_dir=tmp_path)
    assert abs(calib["fov_deg"] - W / PX_PER_DEG) < 3

    link.set_neck(60)
    room_x = cam.left_edge(60) + 100            # a student near the left edge of the picture
    to = focus.target_angle(60, 100, W, calib["deg_per_px"])
    link.set_neck(to)
    x_after = room_x - cam.left_edge(link.neck)
    assert abs(x_after - W / 2) < 15, (to, x_after)   # now (almost) in the middle


def test_calibrate_refuses_when_image_does_not_move(monkeypatch, tmp_path):
    monkeypatch.setattr(focus.time, "sleep", lambda s: None)
    still = np.full((H, W, 3), 100, np.uint8)
    with pytest.raises(RuntimeError, match="hardly moved"):
        focus.calibrate(FakeLink(RS), lambda: still, RS, save_dir=tmp_path)


def test_zoom_keeps_size_and_magnifies_the_centre():
    f = np.zeros((H, W, 3), np.uint8)
    f[H // 2 - 10:H // 2 + 10, W // 2 - 10:W // 2 + 10] = 255     # 20x20 white square in the middle
    z = focus.zoom(f, 2.0)
    assert z.shape == f.shape
    assert 35 <= int((z[:, :, 0] > 128).sum() ** 0.5) <= 45         # now ~40x40
    assert focus.zoom(f, 1.0) is f


def ob(key, near, x=100):
    return Observation(key, np.array([x - 40, 100, x + 40, 300.0]), near, near, None)


def test_trigger_needs_consecutive_frames_and_cooldown():
    tr = focus.FocusTrigger(frames_needed=3, cooldown_s=5)
    assert tr.update(0.0, [ob((0, 1), True)], False, False) is None
    assert tr.update(0.1, [ob((0, 1), False)], False, False) is None   # broken run
    assert tr.update(0.2, [ob((0, 1), True)], False, False) is None
    assert tr.update(0.3, [ob((0, 1), True)], False, False) is None
    assert tr.update(0.4, [ob((0, 1), True)], False, False).key == (0, 1)
    tr.update(1.0, [], False, True)                                   # focusing...
    tr.update(9.0, [], False, False)                                  # ...ended at t=9
    for t in (9.1, 9.2, 9.3):
        assert tr.update(t, [ob((0, 1), True)], False, False) is None  # cooldown
    for t in (14.2, 14.3):
        tr.update(t, [ob((0, 1), True)], False, False)
    assert tr.update(14.4, [ob((0, 1), True)], False, False) is not None


def test_head_focus_stays_then_returns():
    link = FakeLink(RS)
    hs = HeadScanner(link, ScanSettings(mode="focus", views=[60, 90, 120], dwell_s=4), RS)
    assert hs.n_trackers == 4 and hs.focus_idx == 3
    hs.update(0.0)
    hs.view_idx, hs.angle, hs.moving_until = 1, 90, 0.0             # looking at view 1
    assert hs.focus_on(70, 10.0, max_s=20) == 70
    import time; time.sleep(0.05)                                     # servo thread
    assert link.neck == 70 and hs.in_focus
    t0 = hs.view_since
    assert hs.update(t0 + 1.0, suspicious_in_view=False)[0] == 3      # too early to leave
    assert hs.update(t0 + FOCUS_MIN_S + 0.1, suspicious_in_view=True)[0] == 3   # still suspicious: stay
    v, a, _ = hs.update(t0 + FOCUS_MIN_S + 0.2, suspicious_in_view=False)
    assert (v, a) == (1, 90)                                          # back to the view it came from


def test_head_focus_max_time():
    link = FakeLink(RS)
    hs = HeadScanner(link, ScanSettings(mode="focus", views=[60, 90, 120]), RS)
    hs.focus_on(100, 0.0, max_s=20)
    import time; time.sleep(0.05)
    assert hs.update(hs.view_since + 19, suspicious_in_view=True)[0] == 3
    assert hs.update(hs.view_since + 20.5, suspicious_in_view=True)[0] == 0


def test_other_modes_have_no_focus():
    hs = HeadScanner(FakeLink(RS), ScanSettings(mode="sweep", views=[60, 90, 120]), RS)
    assert hs.n_trackers == 3 and hs.focus_on(70, 0.0, 20) is None and not hs.in_focus
