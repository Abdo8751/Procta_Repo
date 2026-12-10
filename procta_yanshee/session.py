"""
Everything a session leaves on disk, so it can be re-run (replay.py) and scored (evaluate.py).

sessions/<name>_<YYYYmmdd-HHMMSS>/
  video.mp4        raw frames exactly as the pipeline received them (no drawings)
  frames.csv       frame_idx, t, view, angle, moving, crop    (one row per recorded frame;
                   crop = phone-detector zoom region in focus mode, empty otherwise)
  alerts_<CFG>.csv alerts produced by the live run (and later by replay.py for other configs)
  events_<CFG>.csv open / extend / close log with times
  gt.csv           ground truth typed live by the operator (seat, event, start_t, end_t)
  head_log.csv     every head command (t, view, angle, reason)
  meta.json        settings, robot info, frame size, fps, start/end times
  keyframes/       one JPEG per alert (for the dashboard / thesis figures)
"""
import csv
import json
import time
from pathlib import Path

import cv2

GT_EVENTS = {"p": "E1_phone", "h": "E3_head", "c": "lookalike", "e": "E2_exchange"}


class Session:
    def __init__(self, root, name, fps_hint=10.0):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.dir = Path(root) / ("%s_%s" % (name, stamp))
        (self.dir / "keyframes").mkdir(parents=True, exist_ok=True)
        self.fps_hint = fps_hint
        self.writer = None
        self.frame_idx = 0
        self.frames_f = open(self.dir / "frames.csv", "w", newline="")
        self.frames_w = csv.writer(self.frames_f)
        self.frames_w.writerow(["frame_idx", "t", "view", "angle", "moving", "crop"])
        self.t_start = time.time()

    def write_frame(self, frame, t, view, angle, moving, crop=None):
        """crop = phone-detector zoom region (focus mode), saved so replay.py can repeat it."""
        if self.writer is None:
            h, w = frame.shape[:2]
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            self.writer = cv2.VideoWriter(str(self.dir / "video.mp4"), fourcc, self.fps_hint, (w, h))
            self.frame_size = (w, h)
        self.writer.write(frame)
        self.frames_w.writerow([self.frame_idx, "%.3f" % t, view, angle, int(bool(moving)),
                                " ".join(str(int(v)) for v in crop) if crop else ""])
        self.frame_idx += 1

    def save_keyframe(self, alert, frame):
        p = self.dir / "keyframes" / ("%s_%04d.jpg" % (alert.config, alert.alert_id))
        cv2.imwrite(str(p), frame)
        return p

    def close(self):
        if self.writer is not None:
            self.writer.release()
        self.frames_f.close()


def write_alerts(path, alerts):
    rows = [a.row() for a in alerts]
    cols = ["alert_id", "view", "track_id", "seat", "event", "config", "open_t", "last_t",
            "close_t", "reason", "confidence", "merged"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


class EventLog:
    def __init__(self, path):
        self.f = open(path, "w", newline="")
        self.w = csv.writer(self.f)
        self.w.writerow(["t", "action", "alert_id", "view", "track_id", "seat", "event", "reason"])

    def log(self, t, action, a):
        self.w.writerow(["%.3f" % t, action, a.alert_id, a.key[0], a.key[1], a.seat, a.event, a.reason])
        self.f.flush()

    def close(self):
        self.f.close()


class GroundTruthKeys:
    """
    Live ground truth from the keyboard (the OpenCV window must have focus):
      1-9  select the seat (S1..S9) the next key refers to
      p    start/stop a PHONE event at that seat
      h    start/stop a HEAD-TURN event at that seat
      c    start/stop a LOOK-ALIKE (calculator, clock glance, stretch...) at that seat
      e    start/stop a MATERIAL EXCHANGE (passing paper/object to a neighbour) at that seat
    Rows are written when an event is stopped; still-open ones are closed at the end.
    """

    def __init__(self, path):
        self.path = path
        self.seat = "S1"
        self.open = {}   # (seat, event) -> start_t
        self.rows = []

    def key(self, ch, t):
        if ch.isdigit() and ch != "0":
            self.seat = "S" + ch
            return "seat %s selected" % self.seat
        ev = GT_EVENTS.get(ch)
        if ev is None:
            return None
        k = (self.seat, ev)
        if k in self.open:
            self.rows.append((self.seat, ev, self.open.pop(k), t))
            self._save()
            return "GT stop %s %s" % k
        self.open[k] = t
        return "GT start %s %s" % k

    def status(self):
        return ["GT open: %s %s" % k for k in self.open]

    def finish(self, t):
        for k, t0 in list(self.open.items()):
            self.rows.append((k[0], k[1], t0, t))
        self.open.clear()
        self._save()

    def _save(self):
        with open(self.path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["seat", "event", "start_t", "end_t"])
            for r in self.rows:
                w.writerow([r[0], r[1], "%.3f" % r[2], "%.3f" % r[3]])


def load_seat_map(path):
    """
    seats.json maps each view to seat columns by horizontal position (0 = left edge, 1 = right edge):
      {"0": [{"seat": "S1", "x0": 0.0, "x1": 0.5}, {"seat": "S2", "x0": 0.5, "x1": 1.0}],
       "1": [...], "2": [...]}
    Make it from the snapshots that  launch.py --snapshots  saves (one per view).
    """
    if not path or not Path(path).exists():
        return None
    data = json.loads(Path(path).read_text())

    def lookup(view, box, frame_w):
        cx = (box[0] + box[2]) / 2.0 / max(frame_w, 1)
        for s in data.get(str(view), []):
            if s["x0"] <= cx < s["x1"]:
                return s["seat"]
        return ""

    return lookup


def save_meta(session_dir, meta):
    Path(session_dir, "meta.json").write_text(json.dumps(meta, indent=2, default=str))
