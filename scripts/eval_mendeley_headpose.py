"""Head-direction check on the Mendeley "Cheating Scenario Dataset in Online Exam" (3 subjects, webcam).

The dataset: 60 scenario folders of consecutive webcam frames (1280x720) with YOLO-format boxes per frame.
Every scenario holds ONE combination for its whole length: head pose (classes 0-4) x eyes (5-10) x mouth
(11-12). The class names are not shipped; from the images: 3 = facing the screen, 1 = head down, 2 = head up,
0 and 4 = head turned sideways (one per side). PROCTA uses head direction only (not eye gaze, not lips).

What is tested: PROCTA's head-turn signal (YOLOv8n-pose: yaw = nose offset from the eye midpoint / eye
distance, |yaw| >= 0.25 -> "turned", as in procta/signals.py) against the labelled head pose, per frame,
and per scenario with the temporal rule (turned in >= 60 % of the frames for >= 3 s).

  python scripts/eval_mendeley_headpose.py --data "C:/.../Cheating Scenario Dataset in Online Exam" [--fps 30]

Output: results/eval/mendeley/frames.csv (numbers only, no images) and summary.md.
The images show real people: they are read from the dataset folder and never copied.
"""

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HEAD = {0: "turned (side A)", 1: "down", 2: "up", 3: "facing screen", 4: "turned (side B)"}
TURNED = {0, 4}
NOSE, LEFT_EYE, RIGHT_EYE = 0, 1, 2


def yaw_from_kp(kp, min_conf=0.3):
    """Same rule as procta/signals.py SignalExtractor._yaw: (yaw or None)."""
    (nx, ny, nc), (lx, ly, lc), (rx, ry, rc) = kp[NOSE], kp[LEFT_EYE], kp[RIGHT_EYE]
    if nc < min_conf:
        return None
    if lc >= min_conf and rc >= min_conf:
        d = ((lx - rx) ** 2 + (ly - ry) ** 2) ** 0.5
        return None if d < 1.0 else (nx - (lx + rx) / 2.0) / d
    if lc >= min_conf or rc >= min_conf:                  # profile: one eye hidden
        ex = lx if lc >= min_conf else rx
        return 1.0 if nx >= ex else -1.0
    return None


def head_class(label_file):
    for line in open(label_file, encoding="utf-8"):
        p = line.split()
        if p and int(p[0]) in HEAD:
            return int(p[0])
    return None


def run(data, out, imgsz=416):
    from ultralytics import YOLO
    model = YOLO(str(ROOT / "models/yolov8n-pose.pt"))
    root = Path(data)
    if (root / root.name).is_dir():
        root = root / root.name
    rows = []
    for d in sorted(root.glob("Scenario *"), key=lambda p: int(p.name.split()[1])):
        for img in sorted(d.glob("*.jpg")):
            gt = head_class(img.with_suffix(".txt"))
            r = model.predict(str(img), imgsz=imgsz, verbose=False)[0]
            yaw = None
            if r.keypoints is not None and len(r.keypoints.data):
                best = int(r.boxes.conf.argmax()) if r.boxes is not None and len(r.boxes) else 0
                yaw = yaw_from_kp(r.keypoints.data[best].tolist())
            rows.append({"scenario": d.name.split()[1], "frame": img.stem, "head_gt": gt,
                         "yaw": "" if yaw is None else round(yaw, 3)})
        print(d.name, len(rows), flush=True)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "frames.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["scenario", "frame", "head_gt", "yaw"])
        w.writeheader()
        w.writerows(rows)
    return rows


def summarize(rows, thr=0.25, fps=30.0, persist_s=3.0, ratio=0.6):
    def turned(r):
        return r["yaw"] not in ("", None) and abs(float(r["yaw"])) >= thr

    rows = [r for r in rows if r["head_gt"] not in ("", None)]
    for r in rows:
        r["head_gt"] = int(r["head_gt"])
    tp = sum(1 for r in rows if r["head_gt"] in TURNED and turned(r))
    fn = sum(1 for r in rows if r["head_gt"] in TURNED and not turned(r))
    fp = sum(1 for r in rows if r["head_gt"] not in TURNED and turned(r))
    tn = sum(1 for r in rows if r["head_gt"] not in TURNED and not turned(r))
    per_cls = defaultdict(Counter)
    for r in rows:
        per_cls[r["head_gt"]]["n"] += 1
        per_cls[r["head_gt"]]["turned"] += turned(r)
        per_cls[r["head_gt"]]["no_face"] += r["yaw"] in ("", None)
    # per scenario: does the temporal rule fire (>= persist_s at >= ratio of frames turned, sliding window)?
    by_s = defaultdict(list)
    for r in rows:
        by_s[r["scenario"]].append(r)
    scen = []
    win = max(1, int(round(persist_s * fps)))
    for s, rs in by_s.items():
        flags = [turned(r) for r in rs]
        fires = len(flags) >= win and any(sum(flags[i:i + win]) >= ratio * win for i in range(len(flags) - win + 1))
        frame_alerts = sum(flags)
        scen.append({"scenario": int(s), "head": rs[0]["head_gt"], "frames": len(rs), "seconds": len(rs) / fps,
                     "turned_share": sum(flags) / len(flags), "frame_level_alerts": frame_alerts,
                     "temporal_fires": fires})
    scen.sort(key=lambda x: x["scenario"])
    return {"frames": len(rows), "tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else float("nan"),
            "recall": tp / (tp + fn) if tp + fn else float("nan"),
            "accuracy": (tp + tn) / len(rows), "per_class": per_cls, "scenarios": scen,
            "thr": thr, "fps": fps, "persist_s": persist_s}


def to_markdown(s):
    L = ["# Mendeley online-exam dataset: PROCTA head-direction check", "",
         f"{s['frames']} labelled frames, 60 scenarios, 3 subjects. 'Turned' = head classes 0 and 4 (sideways); "
         f"facing the screen, head up and head down are negatives. Threshold |yaw| >= {s['thr']}.", "",
         "## Per frame (the head-turn signal alone)", "",
         "| precision | recall | accuracy | TP | FP | FN | TN |", "|---|---|---|---|---|---|---|",
         f"| {s['precision']:.2f} | {s['recall']:.2f} | {s['accuracy']:.2f} | {s['tp']} | {s['fp']} | {s['fn']} | {s['tn']} |",
         "", "| labelled head pose | frames | signal says 'turned' | no face found |", "|---|---|---|---|"]
    for c in sorted(s["per_class"]):
        p = s["per_class"][c]
        L.append(f"| {c} {HEAD[c]} | {p['n']} | {p['turned'] / p['n']:.0%} | {p['no_face'] / p['n']:.0%} |")
    sc = s["scenarios"]
    turned_s = [x for x in sc if x["head"] in TURNED]
    other_s = [x for x in sc if x["head"] not in TURNED]
    L += ["", f"## Per scenario: frame-level vs the temporal rule ({s['persist_s']:.0f} s at >= 60 %, "
              f"assuming {s['fps']:.0f} fps)", "",
          "| scenarios | count | frame-level: scenarios with >= 1 alert | frame-level alerts (frames) | "
          "temporal rule fires |", "|---|---|---|---|---|",
          f"| head turned sideways | {len(turned_s)} | {sum(x['frame_level_alerts'] > 0 for x in turned_s)} | "
          f"{sum(x['frame_level_alerts'] for x in turned_s)} | {sum(x['temporal_fires'] for x in turned_s)} |",
          f"| not turned (screen, up, down) | {len(other_s)} | {sum(x['frame_level_alerts'] > 0 for x in other_s)} | "
          f"{sum(x['frame_level_alerts'] for x in other_s)} | {sum(x['temporal_fires'] for x in other_s)} |",
          "", "Scenarios shorter than the 3 s window can never fire under the temporal rule.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default="results/eval/mendeley")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--reuse", action="store_true", help="re-score frames.csv without running the model")
    a = ap.parse_args()
    out = ROOT / a.out
    if a.reuse:
        rows = list(csv.DictReader(open(out / "frames.csv", encoding="utf-8")))
    else:
        rows = run(a.data, out)
    s = summarize(rows, fps=a.fps)
    (out / "summary.md").write_text(to_markdown(s), encoding="utf-8")
    print(to_markdown(s))


if __name__ == "__main__":
    main()
