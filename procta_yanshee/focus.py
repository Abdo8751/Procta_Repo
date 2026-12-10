"""
Focus mode helpers: turn the head toward a student with a phone in hand, and zoom in digitally.

The camera has a fixed lens, so "zoom" = crop around the centre (where the student is after the
turn) and scale back up to the original size, before detection, recording and display.

To know how far to turn, `--calibrate` measures how many degrees of NeckLR move the image by one
pixel (and in which direction): it takes a frame at two neck angles and finds the image shift with
phase correlation. The result is saved in focus_calib.json and used by `--scan focus`.
"""
import json
import time
from pathlib import Path

import cv2
import numpy as np

CALIB_FILE = Path("focus_calib.json")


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


def zoom(frame, factor, cy_frac=0.5):
    """Digital zoom: crop 1/factor of the frame around (centre x, cy_frac*height), scale back up."""
    if factor <= 1.0:
        return frame
    h, w = frame.shape[:2]
    cw, ch = int(round(w / factor)), int(round(h / factor))
    x0 = (w - cw) // 2
    y0 = int(round(cy_frac * h - ch / 2.0))
    y0 = max(0, min(h - ch, y0))
    return cv2.resize(frame[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)


class FocusTrigger:
    """
    Decides when to focus: the same person (view, track id) must have a phone in hand in
    `frames_needed` consecutive processed frames (one false detection is not enough), and not
    within `cooldown_s` after the previous focus ended (so it doesn't bounce straight back).
    """

    def __init__(self, frames_needed=3, cooldown_s=5.0):
        self.frames_needed = frames_needed
        self.cooldown_s = cooldown_s
        self.counts = {}
        self.was_focused = False
        self.released_t = -1e9

    def update(self, now, observations, moving, in_focus):
        """Returns the Observation to focus on, or None."""
        if self.was_focused and not in_focus:
            self.released_t = now
        self.was_focused = in_focus
        if moving or in_focus or now - self.released_t < self.cooldown_s:
            self.counts.clear()
            return None
        hits = {ob.key: ob for ob in observations if ob.phone_near}
        self.counts = {k: self.counts.get(k, 0) + 1 for k in hits}
        best = max(self.counts, key=self.counts.get, default=None)
        if best is not None and self.counts[best] >= self.frames_needed:
            self.counts.clear()
            return hits[best]
        return None
