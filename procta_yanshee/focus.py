"""
Focus mode: a live tracker. The head patrols in small steps; when students do something
suspicious it follows them in small steps, keeping the whole group in view, until it ends.

  patrol  - HeadScanner pans between the lowest and highest --views angle in PATROL_STEP_DEG steps
  lock on - a student with a phone in hand (FRAMES_NEEDED frames in a row) or whom the verifier is
            already building up suspicion about (phone or head turns) joins the followed group;
            more students can join while following
  follow  - the head aims at the middle of the group: if that is more than DEADBAND of the width
            off-centre in OFF_FRAMES frames in a row, it is nudged by (offset x deg_per_px x GAIN),
            at most MAX_STEP_DEG per step
  release - a student leaves the group after LOST_S unseen; following ends when nobody in the group
            was suspicious for RELEASE_S, nobody is left, or after --focus-max

Everything runs in ONE view with ONE tracker, so the evidence for a student is never reset by a
head move (small moves keep ByteTrack's identities).

"Zoom": the camera has a fixed lens, so in focus mode the phone detector runs on a 2x crop around
EVERY person (Detector(person_crops=True)); the pose model still sees the whole frame.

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
DEADBAND = 0.12       # don't move while the group centre is within +-12% of the width from the centre
OFF_FRAMES = 2        # ... and only after it was off-centre in 2 processed frames in a row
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
    """
    Decides whom to follow and nudges the head. Several students can be followed at once: the head
    aims at the middle of the group of all suspicious students, so they all stay in view.
    """

    def __init__(self, deg_per_px, max_s=30.0):
        self.dpp, self.max_s = deg_per_px, max_s
        self.active = False
        self.targets = {}         # key -> {"box", "seen", "susp"}
        self.counts = {}
        self.released_t = -1e9
        self.started = 0.0
        self.off_frames = 0

    def update(self, now, frame_shape, observations, moving, is_suspicious, scanner):
        """Call once per loop. Returns a short message for the screen when something changes."""
        h, w = frame_shape[:2]
        msgs = []
        if not moving:
            self._match(observations, now, w, is_suspicious)
            if not self.active and now - self.released_t < COOLDOWN_S:
                self.counts.clear()
            else:
                hot = {ob.key: ob for ob in observations
                       if ob.key not in self.targets and (ob.phone_near or is_suspicious(ob.key))}
                self.counts = {k: self.counts.get(k, 0) + 1 for k in hot}
                for k, n in list(self.counts.items()):
                    if n >= FRAMES_NEEDED:
                        self.targets[k] = {"box": hot[k].box, "seen": now, "susp": now}
                        del self.counts[k]
                        msgs.append("+id%d (%s)" % (k[1], "phone" if hot[k].phone_near else "suspicious"))
                        if not self.active:
                            self.active, self.started, self.off_frames = True, now, 0
                            scanner.tracking = True
        if not self.active:
            return None

        for k, tg in list(self.targets.items()):
            if now - tg["seen"] > LOST_S:
                del self.targets[k]
                msgs.append("-id%d (lost)" % k[1])
        reason = None
        if not self.targets:
            reason = "students lost"
        elif now - self.started > self.max_s:
            reason = "max %.0f s" % self.max_s
        elif now - self.started >= MIN_TRACK_S and all(now - tg["susp"] > RELEASE_S for tg in self.targets.values()):
            reason = "activity ended"
        if reason:
            self.active, self.targets, self.counts = False, {}, {}
            self.released_t = now
            scanner.tracking = False
            return "TRACK end (%s)" % reason
        if not moving:
            self._aim(now, w, scanner)
        return ("TRACK " + ", ".join(msgs)) if msgs else None

    def _match(self, observations, now, w, is_suspicious):
        """Update every followed student: same track id, or else the nearest free person (ID switch)."""
        by_key = {ob.key: ob for ob in observations}
        free = [ob for ob in observations if ob.key not in self.targets]
        for k in list(self.targets):
            tg = self.targets[k]
            ob = by_key.get(k)
            if ob is None and free:
                cx = (tg["box"][0] + tg["box"][2]) / 2.0
                ob = min(free, key=lambda o: abs((o.box[0] + o.box[2]) / 2.0 - cx))
                if abs((ob.box[0] + ob.box[2]) / 2.0 - cx) > 0.25 * w:
                    ob = None
                else:
                    free.remove(ob)
                    del self.targets[k]
                    k = ob.key
                    self.targets[k] = tg
            if ob is not None:
                tg["box"], tg["seen"] = ob.box, now
                if ob.phone_near or is_suspicious(ob.key):
                    tg["susp"] = now

    @property
    def group_box(self):
        """Box around all followed students (for drawing)."""
        if not self.targets:
            return None
        b = np.array([tg["box"] for tg in self.targets.values()])
        return b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()

    def _aim(self, now, w, scanner):
        x0, _, x1, _ = self.group_box
        cx = (x0 + x1) / 2.0
        if abs(cx - w / 2.0) <= DEADBAND * w:
            self.off_frames = 0
            return
        self.off_frames += 1
        if self.off_frames < OFF_FRAMES:   # off-centre twice in a row before moving: less jitter
            return
        self.off_frames = 0
        step = target_angle(0.0, cx, w, self.dpp) * GAIN
        scanner.nudge(max(-MAX_STEP_DEG, min(MAX_STEP_DEG, step)), now)
