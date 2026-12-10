"""
Re-run a recorded session offline with any configuration, on exactly the same frames.

This is how B0, B1, B2 and B3 are compared fairly: the robot session is recorded once, then every
configuration sees identical video, identical head positions and identical timestamps.

  python replay.py sessions/trial1_20261210-101500 --configs B0 B1 B2 B3
  python replay.py sessions/trial1_... --configs B0 B3 --show      # watch it while it runs
"""
import argparse
import csv
import json
from pathlib import Path

import cv2

from procta_yanshee.config import DetectionSettings, VerifierSettings
from procta_yanshee.context import ExamContext
from procta_yanshee.session import EventLog, load_seat_map, write_alerts
from procta_yanshee.verifier import Verifier


def load_frames(session_dir):
    rows = []
    with open(Path(session_dir) / "frames.csv") as f:
        for r in csv.DictReader(f):
            crop = tuple(int(v) for v in r["crop"].split()) if r.get("crop") else None  # focus-mode zoom
            rows.append((float(r["t"]), int(r["view"]), int(r["moving"]), crop))
    return rows


def load_context(session_dir, path=None):
    """The exam context the live session used (saved in meta.json), else the given / default file."""
    meta = Path(session_dir) / "meta.json"
    saved = json.loads(meta.read_text()).get("exam_context") if meta.exists() else None
    if saved and not path:
        return ExamContext(saved)
    return ExamContext.load(path or "exam_context.json")


def replay(session_dir, configs, imgsz=416, seats=None, show=False, detector=None, context=None):
    session_dir = Path(session_dir)
    frames = load_frames(session_dir)
    exam_context = load_context(session_dir, context)
    if exam_context is not None:
        print("  exam context for B2/B3: %s" % (exam_context.exam or "unnamed"))
    n_views = max(fr[1] for fr in frames) + 1 if frames else 1
    ds = DetectionSettings(imgsz=imgsz)
    if detector is None:
        from procta_yanshee.detector import Detector
        meta = session_dir / "meta.json"
        args = json.loads(meta.read_text()).get("args", {}) if meta.exists() else {}
        person_crops = bool(args.get("person_crops"))  # repeat the live phone detection exactly
        if person_crops:
            print("  phone detection on person crops (as in the live session)")
        detector = Detector(ds, n_views, person_crops=person_crops)
    verifiers = {c: Verifier(VerifierSettings(config=c), ds, exam_context=exam_context) for c in configs}
    logs = {c: EventLog(session_dir / ("events_%s.csv" % c)) for c in configs}
    seat_map = load_seat_map(seats or session_dir / "seats.json") or load_seat_map("seats.json")

    cap = cv2.VideoCapture(str(session_dir / "video.mp4"))
    i, t = 0, 0.0
    while True:
        ok, frame = cap.read()
        if not ok or i >= len(frames):
            break
        t, view, moving, crop = frames[i]
        i += 1
        if moving:
            continue
        for v in verifiers.values():
            v.frame_wh = (frame.shape[1], frame.shape[0])
        if seat_map:
            w = frame.shape[1]
            for v in verifiers.values():
                if v.seat_lookup is None:
                    v.seat_lookup = lambda vv, b, w=w: seat_map(vv, b, w)
        # detect ONCE, feed every configuration (with the same phone zoom as live, if any)
        obs, _ = detector(frame, view, phone_crop=crop) if crop else detector(frame, view)
        for c, v in verifiers.items():
            for action, a in v.update(t, view, obs):
                logs[c].log(t, action, a)
        if show:
            cv2.imshow("replay", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
        if i % 200 == 0:
            print("  frame %d / %d" % (i, len(frames)))
    cap.release()
    if show:
        cv2.destroyAllWindows()
    for c, v in verifiers.items():
        for action, a in v.finish(t):
            logs[c].log(t, action, a)
        logs[c].close()
        write_alerts(session_dir / ("alerts_%s.csv" % c), v.alerts)
        print("%s: %d alerts -> %s" % (c, len(v.alerts), session_dir / ("alerts_%s.csv" % c)))
        if v.context_skips:
            print("    exam context suppressed: " + ", ".join("%s x%d" % kv for kv in v.context_skips.items()))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("session_dir")
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "B2", "B3"])
    p.add_argument("--imgsz", type=int, default=416)
    p.add_argument("--seats", default=None)
    p.add_argument("--show", action="store_true")
    p.add_argument("--context", default=None, help="exam context file (default: the one the session used)")
    a = p.parse_args()
    replay(a.session_dir, a.configs, a.imgsz, a.seats, a.show, context=a.context)
