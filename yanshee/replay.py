"""
Re-run a recorded session offline with any configuration, on exactly the same frames.

This is how B0, B1, B2 and B3 are compared fairly: the robot session is recorded once, then every
configuration sees identical video, identical head positions and identical timestamps.

  python replay.py sessions/trial1_20261210-101500 --configs B0 B1 B2 B3
  python replay.py sessions/trial1_... --configs B0 B3 --show      # watch it while it runs
  python replay.py sessions/trial1_... --from-obs                  # no YOLO: re-run the rules on the
                                                                   # logged observations.csv (seconds)
"""
import argparse
import csv
import json
from dataclasses import fields
from pathlib import Path

import cv2

from procta_yanshee import thresholds as head_thr
from procta_yanshee.config import DetectionSettings, VerifierSettings
from procta_yanshee.context import ExamContext
from procta_yanshee.session import EventLog, load_seat_map, read_observations, write_alerts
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


def session_detection_settings(meta):
    """DetectionSettings as recorded in meta.json (unknown / missing fields: config.py defaults)."""
    rec = (meta.get("settings") or {}).get("DetectionSettings") or {}
    known = {f.name for f in fields(DetectionSettings)}
    return DetectionSettings(**{k: v for k, v in rec.items() if k in known})


def run_from_obs(session_dir, settings, seats=None, context=None, detection=None, record=False):
    """Re-run the verifier on the logged observations (observations.csv), no YOLO.
    settings: {name: VerifierSettings}; detection: DetectionSettings (default: config.py values, e.g. a copy
    with another head_turn_ratio for tools/sweep.py --head-ratio). Returns ({name: Verifier}, {name: [(t, action, Alert)]}).
    The verifier sees exactly what it saw live: the same processed frames, times, views and observations."""
    session_dir = Path(session_dir)
    frames = load_frames(session_dir)
    obs = read_observations(session_dir / "observations.csv")
    meta_p = session_dir / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    fw = meta.get("frame_size")
    exam_context = load_context(session_dir, context)
    seat_map = load_seat_map(seats or session_dir / "seats.json") or load_seat_map("seats.json")
    changes = []
    if detection is not None:
        ds = detection
    else:   # the thresholds the live session used (meta.json), and any changes made live from the panel
        ds = session_detection_settings(meta)
        changes = head_thr.changes(session_dir)
    vers = {n: Verifier(vs, ds, exam_context=exam_context) for n, vs in settings.items()}
    if record:   # keep every per-frame decision (for trace figures)
        for v in vers.values():
            v.decisions = []
    for v in vers.values():
        if fw:
            v.frame_wh = tuple(fw)
            if seat_map:
                v.seat_lookup = lambda vv, b, w=fw[0]: seat_map(vv, b, w)
    events = {n: [] for n in settings}
    t = 0.0
    for i, (t, view, moving, _crop) in enumerate(frames):
        while changes and changes[0][0] <= t:
            head_thr.apply(ds, changes.pop(0)[1])
        if moving:
            continue
        o = obs.get(i, [])
        for n, v in vers.items():
            events[n] += [(t, a, al) for a, al in v.update(t, view, o)]
    for n, v in vers.items():
        events[n] += [(t, a, al) for a, al in v.finish(t)]
    return vers, events


def replay_from_obs(session_dir, configs, seats=None, context=None):
    session_dir = Path(session_dir)
    vers, events = run_from_obs(session_dir, {c: VerifierSettings(config=c) for c in configs}, seats, context)
    for c, v in vers.items():
        log = EventLog(session_dir / ("events_%s.csv" % c))
        for t, action, a in events[c]:
            log.log(t, action, a)
        log.close()
        write_alerts(session_dir / ("alerts_%s.csv" % c), v.alerts)
        print("%s: %d alerts -> %s  (from observations.csv)" % (c, len(v.alerts), session_dir / ("alerts_%s.csv" % c)))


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
    p.add_argument("--from-obs", action="store_true", help="re-run the rules on observations.csv, no YOLO")
    a = p.parse_args()
    if a.from_obs:
        replay_from_obs(a.session_dir, a.configs, a.seats, a.context)
    else:
        replay(a.session_dir, a.configs, a.imgsz, a.seats, a.show, context=a.context)
