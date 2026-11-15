"""PROCTA's own ground truth (scripts/label_video.py, the Webots simulator) -> common labels.

Own format: event_type,start_s,end_s,seat,note
  event_type  phone_in_hand | material_exchange | head_turned | lookalike_<kind>
  note        simulator: "inc=<n> <role> k/n" groups the rounds of one cheating student
"""

import csv

LOOKALIKES = {                         # lookalike type -> (event it can be confused with, tag)
    "lookalike_calculator": ("E1", "calculator"),
    "lookalike_calculator_lap": ("E1", "calculator under desk"),
    "lookalike_hands_lap": ("E1", "hands in lap"),
    "lookalike_clock": ("E3", "clock"),
    "lookalike_glance": ("E3", "short glance"),
    "lookalike_single_look": ("E3", "single look"),
    "lookalike_authorised_exchange": ("E2", "invigilator hand-over"),
}
REAL = {"phone_in_hand": "E1", "material_exchange": "E2", "head_turned": "E3"}


def convert(gt_rows):
    out = []
    for r in gt_rows:
        t, seat, note = r["event_type"], r.get("seat", ""), r.get("note", "") or ""
        inc = note.split()[0] if note.startswith("inc=") else ""
        if t in REAL:
            ev, tag = REAL[t], ""
        elif t in LOOKALIKES:
            ev, tag = LOOKALIKES[t]
        elif t == "lookalike_fidget":                  # an everyday movement can look like a phone or a head turn
            for ev in ("E1", "E3"):
                out.append({"student_id": seat, "event": ev, "start_s": float(r["start_s"]),
                            "end_s": float(r["end_s"]), "lookalike_tag": "everyday movement", "incident": ""})
            continue
        else:
            continue
        out.append({"student_id": seat, "event": ev, "start_s": float(r["start_s"]), "end_s": float(r["end_s"]),
                    "lookalike_tag": tag, "incident": inc})
    return out


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return convert(list(csv.DictReader(f)))
