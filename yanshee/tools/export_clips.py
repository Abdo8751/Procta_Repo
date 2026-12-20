"""
Evidence clips for a BLINDED review: 3 s before to 3 s after each alert.

  python tools/export_clips.py sessions/T1_20261210-140000 --config B3 B0

Writes into the session folder:
  clips/<random id>.mp4        one clip per alert; names are random and the order is shuffled, so the
                               reviewer cannot tell B0 from B3 (the alerted student's box is drawn)
  clips/review_sheet.csv       give the reviewer the clips/ folder: clip, usable_yes_no,
                               decision_confirm_dismiss, seconds_to_decide (blank, to fill in)
  review_key_PRIVATE.csv       the key (clip -> config, alert id, event, seat, time, reason).
                               Keep it to yourself until the review is done.
Uses video.mp4 + frames.csv (+ observations.csv for the boxes); no YOLO.
"""
import argparse
import csv
import random
import secrets
from pathlib import Path

import cv2

PRE_S, POST_S = 3.0, 3.0


def read(p):
    if not Path(p).exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def export(session_dir, configs, pre=PRE_S, post=POST_S, seed=None):
    d = Path(session_dir)
    frames = read(d / "frames.csv")
    ts = [float(r["t"]) for r in frames]
    if not ts:
        raise SystemExit("no frames.csv in %s" % d)
    fps = max(1.0, (len(ts) - 1) / max(ts[-1] - ts[0], 1e-6))
    boxes = {}
    for o in read(d / "observations.csv"):
        boxes[(int(o["frame_idx"]), int(o["view"]), int(o["track_id"]))] = tuple(
            int(float(o[k])) for k in ("x1", "y1", "x2", "y2"))

    items = []
    for cfg in configs:
        for a in read(d / ("alerts_%s.csv" % cfg)):
            t = float(a["open_t"])
            items.append(dict(config=cfg, alert_id=a["alert_id"], event=a["event"], seat=a.get("seat", ""),
                              view=int(a["view"]), track_id=int(a["track_id"]), open_t=t, reason=a.get("reason", ""),
                              f0=next((i for i, x in enumerate(ts) if x >= t - pre), len(ts) - 1),
                              f1=max((i for i, x in enumerate(ts) if x <= t + post), default=0)))
    rnd = random.Random(seed)
    rnd.shuffle(items)
    out = d / "clips"
    out.mkdir(exist_ok=True)
    for it in items:
        it["clip"] = "clip_%s.mp4" % secrets.token_hex(4)

    cap = cv2.VideoCapture(str(d / "video.mp4"))
    writers = {}
    i = 0
    last = max((it["f1"] for it in items), default=-1)
    while i <= last:
        ok, frame = cap.read()
        if not ok:
            break
        for it in items:
            if it["f0"] <= i <= it["f1"]:
                if it["clip"] not in writers:
                    h, w = frame.shape[:2]
                    writers[it["clip"]] = cv2.VideoWriter(str(out / it["clip"]), cv2.VideoWriter_fourcc(*"mp4v"),
                                                          fps, (w, h))
                img = frame.copy()
                b = boxes.get((i, it["view"], it["track_id"]))
                if b:
                    cv2.rectangle(img, b[:2], b[2:], (40, 170, 255), 2)
                cv2.putText(img, "%+.1f s" % (ts[i] - it["open_t"]), (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                            (255, 255, 255), 2)
                writers[it["clip"]].write(img)
            elif i > it["f1"] and it["clip"] in writers:
                writers.pop(it["clip"]).release()
        i += 1
    cap.release()
    for w in writers.values():
        w.release()

    with open(out / "review_sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["clip", "usable_yes_no", "decision_confirm_dismiss", "seconds_to_decide"])
        for it in items:
            w.writerow([it["clip"], "", "", ""])
    with open(d / "review_key_PRIVATE.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["clip", "config", "alert_id", "event", "seat", "view", "track_id", "open_t", "reason"])
        for it in items:
            w.writerow([it["clip"], it["config"], it["alert_id"], it["event"], it["seat"], it["view"],
                        it["track_id"], "%.3f" % it["open_t"], it["reason"]])
    print("%d clips -> %s  (reviewer gets this folder + review_sheet.csv)" % (len(items), out))
    print("private key -> %s  (do NOT give this to the reviewer)" % (d / "review_key_PRIVATE.csv"))
    return items


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="blinded evidence clips around each alert")
    p.add_argument("session")
    p.add_argument("--config", nargs="+", default=["B3", "B0"])
    p.add_argument("--pre", type=float, default=PRE_S)
    p.add_argument("--post", type=float, default=POST_S)
    a = p.parse_args()
    export(a.session, a.config, a.pre, a.post)
