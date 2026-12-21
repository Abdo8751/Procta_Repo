"""
Head thresholds (left / right / down) that can be changed while a session runs - from the demo panel.

The panel writes a small JSON file  {"left": 0.28, "right": 0.28, "down": 0.0};  launch.py checks it about once a
second and applies a change to the running DetectionSettings (the verifier reads them every frame). Every value
that was in force is written to thresholds.csv in the session (t, left, right, down), so replay.py --from-obs
repeats the session exactly, changes included.

  left / right  how far the nose may move toward the image left / right of the student's straight-ahead
                position, as a fraction of the shoulder width (config default: head_turn_ratio = 0.28)
  down          how far the nose height above the shoulders may drop below the student's own baseline,
                as a fraction of the shoulder width (0 = looking down is not checked; the default)
"""
import json
import os
from pathlib import Path

FIELDS = {"left": "head_left_ratio", "right": "head_right_ratio", "down": "head_down_ratio"}
LIMITS = {"left": (0.05, 1.5), "right": (0.05, 1.5), "down": (0.0, 1.5)}
COLS = ["t", "left", "right", "down"]


def current(ds):
    return {"left": round(ds.left_thr(), 4), "right": round(ds.right_thr(), 4), "down": round(ds.head_down_ratio, 4)}


def validate(values):
    """-> {key: float} for the keys given; ValueError with a readable message if a value is wrong."""
    out = {}
    for k, v in (values or {}).items():
        if k not in FIELDS:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            raise ValueError("%s: '%s' is not a number" % (k, v))
        lo, hi = LIMITS[k]
        if not lo <= f <= hi:
            raise ValueError("%s must be between %.2f and %.2f (got %.3f)" % (k, lo, hi, f))
        out[k] = f
    return out


def apply(ds, values):
    """Set the given thresholds on ds. -> True if anything changed."""
    before = current(ds)
    for k, f in validate(values).items():
        setattr(ds, FIELDS[k], f)
    return current(ds) != before


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(path, values):
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(validate(values), indent=1), encoding="utf-8")
    os.replace(tmp, p)   # atomic: launch.py never reads half a file


class LiveThresholds:
    """Polls the panel's JSON file during a session and applies + logs changes."""

    def __init__(self, path, ds, log=None, every_s=1.0):
        self.path, self.ds, self.log, self.every_s = path, ds, log, every_s
        self.mtime, self.last_check = None, 0.0

    def start(self, t):
        """Apply the file once before the session starts; log the values in force at t."""
        self._check(force=True)
        if self.log is not None:
            self.log.row("%.3f" % t, *[current(self.ds)[k] for k in ("left", "right", "down")])
        return current(self.ds)

    def poll(self, t, wall):
        """-> a message when the thresholds changed, else None. Cheap: one stat() per second."""
        if not self.path or wall - self.last_check < self.every_s:
            return None
        self.last_check = wall
        if not self._check():
            return None
        c = current(self.ds)
        if self.log is not None:
            self.log.row("%.3f" % t, c["left"], c["right"], c["down"])
        return "head thresholds now left %.2f right %.2f down %s" % (
            c["left"], c["right"], "off" if not c["down"] else "%.2f" % c["down"])

    def _check(self, force=False):
        if not self.path:
            return False
        try:
            m = os.path.getmtime(self.path)
        except OSError:
            return False
        if not force and m == self.mtime:
            return False
        self.mtime = m
        try:
            return apply(self.ds, load(self.path))
        except ValueError as e:
            print("[WARN] head thresholds file ignored: %s" % e)
            return False


def changes(session_dir):
    """thresholds.csv -> [(t, {left, right, down})] sorted by time ([] for older sessions)."""
    import csv
    p = Path(session_dir) / "thresholds.csv"
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        rows = [(float(r["t"]), {k: float(r[k]) for k in ("left", "right", "down")}) for r in csv.DictReader(f)]
    return sorted(rows, key=lambda x: x[0])
