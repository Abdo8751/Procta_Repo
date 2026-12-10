"""
Focus mode: a live tracker. The head patrols in small steps; when a student does something
suspicious it follows that student in small steps, keeping them centred, until the activity ends.

  patrol  - HeadScanner pans between the lowest and highest --views angle in PATROL_STEP_DEG steps
  lock on - FocusController picks a student with a phone in hand (3 frames in a row) or whom the
            verifier is already building up suspicion about (phone or head turns)
  follow  - every processed frame, if the student is more than DEADBAND of the width off-centre,
            the head is nudged by (offset x deg_per_px x GAIN), at most MAX_STEP_DEG per step
  release - after RELEASE_S without suspicion, LOST_S without seeing the student, or --focus-max

Everything runs in ONE view with ONE tracker, so the evidence for a student is never reset by a
head move (small moves keep ByteTrack's identities).

"Zoom": the camera has a fixed lens, so while following, the phone detector runs on a crop around
the student (at least 1/zoom of the frame); the pose model still sees the whole frame, so the
student is never cut off. The crop is saved per frame (frames.csv), so replay.py repeats it.

`--calibrate` measures how many degrees of NeckLR move the image by one pixel (and in which
direction) with phase correlation between two head angles; saved in focus_calib.json.
"""
import json
import time
from pathlib import Path

import cv2
import numpy as np

CALIB_FILE = Path("focus_calib.json")

FRAMES_NEEDED = 3     # consecutive frames with a phone in hand / suspicion before locking on
DEADBAND = 0.10       # don't move while the student is within +-10% of the width from the centre
GAIN = 0.6            # move 60% of the way per step (smooth, no overshoot)
MAX_STEP_DEG = 8.0    # largest single correction
RELEASE_S = 3.0       # let go after this long without suspicion ...
MIN_TRACK_S = 4.0     # ... but follow at least this long
LOST_S = 3.0          # let go if the student is not seen for this long
COOLDOWN_S = 3.0      # after letting go, patrol at least this long before locking on again


# ---------- calibration ----------
def image_shift(a, b):
    """Horizontal/vertical shift (px) of the scene content from frame a to frame b, and a confidence."""
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32)
    win = cv2.createHanningWindow((ga.shape[1], ga.shape[0]), cv2.CV_32F)
    (dx, dy), response = cv2.phaseCorrelate(ga, gb, win)
    return dx, dy, response


def calibrate(link, grab, rs, a=80, b=100, save_dir=Path(".")):
    """
    Turn the head a -> b -> a, measure the image shift each way and return the calibration dict:
      deg_per_px: NeckLR degrees that move the scene by +1 px to the right (sign included).
    grab() must return the newest camera frame after the head has settled.
    Raises RuntimeError with a plain-language reason if the measurement is not trustworthy.
    """
    frames = []
    for angle in (a, b, a):
        link.set_neck(angle)
        time.sleep(rs.neck_runtime_ms / 1000.0 + rs.settle_s + 0.5)
        f = grab()
        if f is None:
            raise RuntimeError("no camera frame at NeckLR %d" % angle)
        frames.append(f)
    link.set_neck(rs.neck_center)
    cv2.imwrite(str(Path(save_dir) / "calib_a.jpg"), frames[0])
    cv2.imwrite(str(Path(save_dir) / "calib_b.jpg"), frames[1])

    dx1, dy1, r1 = image_shift(frames[0], frames[1])   # a -> b
    dx2, dy2, r2 = image_shift(frames[1], frames[2])   # b -> a (should be the opposite)
    dx = (dx1 - dx2) / 2.0
    if abs(dx) < 20:
        raise RuntimeError("the image hardly moved (%.1f px) when the head turned %d deg: is the robot's "
                           "view blocked, or the scene completely plain?" % (dx, b - a))
    if abs(dx1 + dx2) > 0.25 * abs(dx) or min(r1, r2) < 0.03:
        raise RuntimeError("the measurement was inconsistent (%.1f px vs %.1f px, confidence %.2f/%.2f): "
                           "keep people still in front of the robot and run --calibrate again"
                           % (dx1, -dx2, r1, r2))
    w = frames[0].shape[1]
    deg_per_px = (b - a) / dx
    return {"deg_per_px": deg_per_px, "shift_px": dx, "angles": [a, b], "frame_w": w,
            "fov_deg": abs(deg_per_px) * w, "confidence": round(min(r1, r2), 3),
            "measured": time.strftime("%Y-%m-%d %H:%M:%S")}


def save_calib(calib, path=CALIB_FILE):
    Path(path).write_text(json.dumps(calib, indent=2))


def load_calib(path=CALIB_FILE):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else None


# ---------- aiming and zoom ----------
def target_angle(angle, x_px, frame_w, deg_per_px):
    """NeckLR angle that brings the image column x_px to the centre of the frame."""
    return angle + (frame_w / 2.0 - x_px) * deg_per_px


def crop_around(box, frame_w, frame_h, zoom, margin=1.3):
    """Crop (x0, y0, x1, y1) around a person box: the box plus a margin, at least 1/zoom of the frame."""
    cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    cw = min(frame_w, max((box[2] - box[0]) * margin, frame_w / zoom))
    ch = min(frame_h, max((box[3] - box[1]) * margin, frame_h / zoom))
    x0 = int(max(0, min(frame_w - cw, cx - cw / 2.0)))
    y0 = int(max(0, min(frame_h - ch, cy - ch / 2.0)))
    return x0, y0, int(x0 + cw), int(y0 + ch)


def key_suspicious(verifier, key):
    """Same rule as Verifier.suspicious(), but for one student: an open alert or >= 30% positive frames."""
    for (k, _ev), st in verifier.streams.items():
        if k != key:
            continue
        if st.open_alert is not None:
            return True
        if st.window and sum(v for _, v in st.window) / len(st.window) >= 0.3:
            return True
    return False


class FocusController:
    """Decides whom to follow and nudges the head (see the module docstring)."""

    def __init__(self, deg_per_px, zoom=2.0, max_s=20.0):
        self.dpp, self.zoom, self.max_s = deg_per_px, zoom, max_s
        self.active = False
        self.key = None
        self.box = None
        self.crop = None          # phone-detector crop for the next frame (None = whole frame)
        self.counts = {}
        self.released_t = -1e9
        self.started = self.last_seen = self.last_susp = 0.0

    def update(self, now, frame_shape, observations, moving, is_suspicious, scanner):
        """Call once per loop. Returns a short message for the screen when something changes."""
        h, w = frame_shape[:2]
        if not self.active:
            if moving or now - self.released_t < COOLDOWN_S:
                self.counts.clear()
                return None
            hits = {ob.key: ob for ob in observations if ob.phone_near or is_suspicious(ob.key)}
            self.counts = {k: self.counts.get(k, 0) + 1 for k in hits}
            best = max(self.counts, key=self.counts.get, default=None)
            if best is None or self.counts[best] < FRAMES_NEEDED:
                return None
            ob = hits[best]
            self.active, self.key, self.box = True, ob.key, ob.box
            self.started = self.last_seen = self.last_susp = now
            self.counts.clear()
            scanner.tracking = True
            self._aim(now, w, h, scanner)
            return "TRACK start id%d (%s)" % (ob.key[1], "phone" if ob.phone_near else "suspicious")

        if not moving:
            ob = self._find(observations, w)
            if ob is not None:
                self.key, self.box, self.last_seen = ob.key, ob.box, now
                if ob.phone_near or is_suspicious(ob.key):
                    self.last_susp = now
        reason = None
        if now - self.last_seen > LOST_S:
            reason = "student lost"
        elif now - self.started > self.max_s:
            reason = "max %.0f s" % self.max_s
        elif now - self.started >= MIN_TRACK_S and now - self.last_susp > RELEASE_S:
            reason = "activity ended"
        if reason:
            self.active, self.key, self.box, self.crop = False, None, None, None
            self.released_t = now
            scanner.tracking = False
            return "TRACK end (%s)" % reason
        if not moving and self.last_seen == now:
            self._aim(now, w, h, scanner)
        return None

    def _find(self, observations, w):
        """The followed student: same track id, or else the nearest person (ID switch after a move)."""
        for ob in observations:
            if ob.key == self.key:
                return ob
        if self.box is None or not observations:
            return None
        cx = (self.box[0] + self.box[2]) / 2.0
        near = [ob for ob in observations if abs((ob.box[0] + ob.box[2]) / 2.0 - cx) < 0.25 * w]
        return min(near, key=lambda ob: abs((ob.box[0] + ob.box[2]) / 2.0 - cx), default=None)

    def _aim(self, now, w, h, scanner):
        self.crop = crop_around(self.box, w, h, self.zoom) if self.zoom > 1 else None
        cx = (self.box[0] + self.box[2]) / 2.0
        if abs(cx - w / 2.0) <= DEADBAND * w:
            return
        step = target_angle(0.0, cx, w, self.dpp) * GAIN
        step = max(-MAX_STEP_DEG, min(MAX_STEP_DEG, step))
        scanner.nudge(step, now)
