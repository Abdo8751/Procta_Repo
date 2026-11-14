"""Common label format for every dataset (handoff section 8.2).

labels/<session>.csv:  student_id,event,start_s,end_s,lookalike_tag[,incident]

  student_id     seat / track / subject id; a material exchange between two students is "A+B" (order-free)
  event          E1 (phone interaction), E2 (material exchange), E3 (head-direction deviation)
  start_s, end_s seconds from the start of the session video
  lookalike_tag  empty for a real event; otherwise the look-alike (calculator, clock, invigilator, ...).
                 A look-alike row is NOT a target: an alert on it is a false alert, counted per tag.
                 Its `event` is the event it can be confused with.
  incident       optional: rows with the same incident id are one cheating incident (e.g. a phone taken
                 out 3 times); recall and delay are then counted per incident, not per row.
"""

import csv
from pathlib import Path

COLS = ["student_id", "event", "start_s", "end_s", "lookalike_tag", "incident"]
EVENTS = {"E1": "phone interaction", "E2": "material exchange", "E3": "head-direction deviation"}
# pipeline / simulator event names -> E-codes
EVENT_ALIASES = {"phone_in_hand": "E1", "phone": "E1", "E1": "E1",
                 "material_exchange": "E2", "exchange": "E2", "E2": "E2",
                 "head_turned": "E3", "head_turn": "E3", "E3": "E3"}


def norm_event(e):
    return EVENT_ALIASES.get(str(e).strip())


def norm_student(s):
    """'B2+F2' == 'F2+B2'; the invigilator is not a student."""
    parts = sorted(p.strip() for p in str(s).split("+") if p.strip() and p.strip() != "INV")
    return "+".join(parts)


def write_labels(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({"lookalike_tag": "", "incident": "", **r})
    return path


def read_labels(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ev = norm_event(r["event"])
            if ev is None:
                raise ValueError(f"{path}: unknown event {r['event']!r} (use {', '.join(EVENTS)})")
            rows.append({"student_id": norm_student(r["student_id"]), "event": ev,
                         "start_s": float(r["start_s"]), "end_s": float(r["end_s"]),
                         "lookalike_tag": (r.get("lookalike_tag") or "").strip(),
                         "incident": (r.get("incident") or "").strip()})
    return rows


def read_alerts(path):
    """Alerts CSV of the pipeline (track_id,event_type,t_alert,t_start,...) -> common rows.
    Alerts of other event types (not E1-E3) are ignored."""
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ev = norm_event(r.get("event_type") or r.get("event"))
            if ev is None:
                continue
            t_alert = float(r["t_alert"])
            t0 = float(r.get("t_start") or t_alert)
            out.append({"student_id": norm_student(r.get("track_id") or r.get("student_id")), "event": ev,
                        "t_start": min(t0, t_alert), "t_alert": t_alert,
                        "confidence": float(r["confidence"]) if r.get("confidence") not in (None, "", "nan") else None})
    return out
