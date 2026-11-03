"""Perception feasibility check on frames saved by the Phase-1 run (results/sim_phase1).

  python sim/tools/feasibility.py [--dir results/sim_phase1] [--no-world]

For every saved camera frame (G1 head camera at 3 aisle positions, static front camera) the
known seat head positions are projected into the image with the saved camera pose. Then:
  * YOLOv8n-pose: which seats got a person box (head projection inside the box), per row, and
    whether the face keypoints needed for head yaw (nose + both eyes) are present
  * head-yaw usability: yaw = (nose - eye midpoint) / eye distance for turned vs writing students
  * phone detection with YOLOv8n COCO 'cell phone' and with YOLO-World + CLIP (if installed):
    is there a phone box next to each student who holds a phone?
  * distance (camera to head) at which persons / phones stop being detected
Writes feasibility.md, feasibility.json and annotated *_det.jpg into the same folder.
"""

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
ROOT = SIM.parent
sys.path.insert(0, str(SIM))
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import hall_layout as H  # noqa: E402
from geometry import project, rows  # noqa: E402
from procta.config import LEFT_EYE, NOSE, RIGHT_EYE, Config  # noqa: E402
from procta.detect import Detector  # noqa: E402

KP_MIN = 0.5


def seat_projections(meta):
    pos, rot = meta["camera_position"], rows(meta["camera_rotation"])
    out = {}
    for seat in H.seat_ids():
        hx, hy, hz = H.head_xyz(seat)
        p = project((hx, hy, hz), pos, rot, meta["width"], meta["height"], meta["fov"])
        if p is None:
            continue
        u, v, d = p
        if 0 <= u < meta["width"] and 0 <= v < meta["height"]:
            hand = project((hx + 0.35, hy - 0.2, hz - 0.45), pos, rot, meta["width"], meta["height"], meta["fov"])
            out[seat] = {"uv": (u, v), "dist": math.dist(pos, (hx, hy, hz)), "hand_uv": hand[:2] if hand else None}
    return out


def detect_persons(pose, img, imgsz):
    """YOLOv8n-pose on one independent image (predict, not track)."""
    r = pose.predict(img, imgsz=imgsz, conf=0.25, classes=[0], verbose=False)[0]
    out = []
    if r.boxes is None or r.keypoints is None:
        return out
    kc = r.keypoints.conf.cpu().numpy() if r.keypoints.conf is not None else None
    for i, b in enumerate(r.boxes.xyxy.cpu().numpy()):
        kxy = r.keypoints.xy[i].cpu().numpy()
        out.append({"box": [float(v) for v in b], "conf": round(float(r.boxes.conf[i]), 3),
                    "kps": [[float(x), float(y), float(kc[i][j]) if kc is not None else 1.0] for j, (x, y) in enumerate(kxy)]})
    return out


def yaw_of(kps):
    n, le, re = kps[NOSE], kps[LEFT_EYE], kps[RIGHT_EYE]
    if min(n[2], le[2], re[2]) < KP_MIN:
        return None
    d = math.dist(le[:2], re[:2])
    return (n[0] - (le[0] + re[0]) / 2) / d if d > 1 else None


def assign(persons, proj):
    """seat -> person whose box contains the projected head (closest box centre wins)."""
    out = {}
    for seat, sp in proj.items():
        u, v = sp["uv"]
        best = None
        for p in persons:
            x1, y1, x2, y2 = p["box"]
            if x1 - 5 <= u <= x2 + 5 and y1 - 15 <= v <= y2 + 5:
                d = abs((x1 + x2) / 2 - u)
                if best is None or d < best[0]:
                    best = (d, p)
        if best:
            out[seat] = best[1]
    used = defaultdict(list)                      # one person box per seat: keep the nearest seat
    for seat, p in out.items():
        used[id(p)].append(seat)
    for seats in used.values():
        if len(seats) > 1:
            keep = min(seats, key=lambda s: proj[s]["dist"])
            for s in seats:
                if s != keep:
                    out.pop(s)
    return out


def phone_near(phones, sp, box):
    """A phone box whose centre lies within the student's person box (or near the projected hand)."""
    hits = []
    for ph in phones:
        cx, cy = (ph["box"][0] + ph["box"][2]) / 2, (ph["box"][1] + ph["box"][3]) / 2
        if box is not None:
            x1, y1, x2, y2 = box
            if x1 - 20 <= cx <= x2 + 20 and y1 <= cy <= y2 + 40:
                hits.append(ph)
                continue
        if sp.get("hand_uv") and math.dist((cx, cy), sp["hand_uv"]) < 60:
            hits.append(ph)
    return max(hits, key=lambda p: p["conf"]) if hits else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_phase1")
    ap.add_argument("--no-world", action="store_true")
    ap.add_argument("--pose-imgsz", type=int, default=1280)
    ap.add_argument("--det-imgsz", type=int, default=1280)
    args = ap.parse_args()
    d = ROOT / args.dir
    truth = json.loads((d / "feasibility_poses.json").read_text(encoding="utf-8"))
    phone_seats = {s for s, t in truth.items() if t["item"] == "phone"}
    calc_seats = {s for s, t in truth.items() if t["item"] == "calculator"}
    turned = {s: t["pose"] for s, t in truth.items() if t["pose"] in ("head_left", "head_right", "look_clock")}

    base = dict(imgsz=args.pose_imgsz, det_imgsz=args.det_imgsz, det_frame_skip=1, async_objects=False,
                phone_conf=0.1, pose_model=str(ROOT / "models/yolov8n-pose.pt"), det_model=str(ROOT / "models/yolov8n.pt"),
                world_model=str(ROOT / "models/yolov8s-worldv2.pt"))
    detectors = {"coco": Detector(Config(**base, object_detector="coco"))}
    if not args.no_world:
        try:
            detectors["world"] = Detector(Config(**base, object_detector="world"))
        except Exception as e:                       # noqa: BLE001
            print(f"YOLO-World + CLIP not available: {e}")

    from ultralytics import YOLO
    pose = YOLO(str(ROOT / "models/yolov8n-pose.pt"))
    frames = sorted(d.glob("g1_*.png")) + sorted(d.glob("static_*.png"))
    report = {}
    for f in frames:
        meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
        img = cv2.imread(str(f))
        proj = seat_projections(meta)
        res = {}
        for name, det in detectors.items():           # phones / objects from the PROCTA detector
            phones, objects = det._detect_objects(img, 0.0)
            res[name] = {"phones": phones, "objects": objects}
        persons = detect_persons(pose, img, args.pose_imgsz)
        match = assign(persons, proj)
        r = {"seats_in_view": len(proj), "persons_detected": len(persons), "per_row": {}, "seats": {}}
        for seat, sp in proj.items():
            p = match.get(seat)
            info = {"dist": round(sp["dist"], 2), "person": bool(p), "conf": p["conf"] if p else None,
                    "face_kps": bool(p and yaw_of(p["kps"]) is not None),
                    "yaw": round(yaw_of(p["kps"]), 2) if p and yaw_of(p["kps"]) is not None else None}
            for name, rr in res.items():
                ph = phone_near(rr["phones"], sp, p["box"] if p else None)
                info[f"phone_{name}"] = round(ph["conf"], 2) if ph else None
            r["seats"][seat] = info
        for row in range(1, H.ROWS + 1):
            ss = [s for s in proj if H.parse(s)[0] == row]
            if ss:
                r["per_row"][row] = {"in_view": len(ss), "detected": sum(r["seats"][s]["person"] for s in ss),
                                     "face_kps": sum(r["seats"][s]["face_kps"] for s in ss),
                                     "dist": f"{min(r['seats'][s]['dist'] for s in ss):.1f}-"
                                             f"{max(r['seats'][s]['dist'] for s in ss):.1f}"}
        report[f.stem] = r
        # annotated image
        vis = img.copy()
        for p in persons:
            x1, y1, x2, y2 = map(int, p["box"])
            cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 200, 0), 1)
            for x, y, c in p["kps"][:5]:
                if c >= KP_MIN:
                    cv2.circle(vis, (int(x), int(y)), 2, (0, 255, 255), -1)
        for name, rr in res.items():
            col = (0, 0, 255) if name == "coco" else (255, 0, 255)
            for ph in rr["phones"]:
                x1, y1, x2, y2 = map(int, ph["box"])
                cv2.rectangle(vis, (x1, y1), (x2, y2), col, 2)
                cv2.putText(vis, f"{name} {ph['conf']:.2f}", (x1, y1 - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, col, 1)
        for seat, sp in proj.items():
            u, v = map(int, sp["uv"])
            ok = seat in match
            cv2.putText(vis, seat, (u - 18, v - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 160, 0) if ok else (0, 0, 255), 1)
        cv2.imwrite(str(d / f"{f.stem}_det.jpg"), vis, [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(f"{f.stem}: {len(persons)} persons, {sum(v['person'] for v in r['seats'].values())}/{len(proj)} seats")

    write_report(d, report, phone_seats, calc_seats, turned, list(detectors))


def write_report(d, report, phone_seats, calc_seats, turned, det_names):
    L = ["# Phase 1 perception feasibility (simulated exam hall)\n",
         "Detections on saved frames; seat positions projected with the exact camera pose. "
         f"Person = YOLOv8n-pose box containing the projected head; face keypoints = nose + both eyes with "
         f"confidence >= {KP_MIN}.\n"]
    L.append("## Persons per row\n")
    L.append("| frame | row | seats in view | person detected | face keypoints | distance (m) |")
    L.append("|---|---|---|---|---|---|")
    for fr, r in report.items():
        for row, x in r["per_row"].items():
            L.append(f"| {fr} | {row} | {x['in_view']} | {x['detected']} | {x['face_kps']} | {x['dist']} |")
    L.append("\n## Detection vs distance (all frames)\n")
    L.append("| distance (m) | seats in view | person detected | face keypoints |")
    L.append("|---|---|---|---|")
    buckets = defaultdict(lambda: [0, 0, 0])
    for r in report.values():
        for s in r["seats"].values():
            b = min(int(s["dist"] // 2) * 2, 12)
            buckets[b][0] += 1
            buckets[b][1] += s["person"]
            buckets[b][2] += s["face_kps"]
    for b in sorted(buckets):
        n, p, fk = buckets[b]
        L.append(f"| {b}-{b + 2} | {n} | {p} ({p / n:.0%}) | {fk} ({fk / n:.0%}) |")
    L.append("\n## Head yaw (nose offset / eye distance)\n")
    L.append("| frame | seat | pose | yaw | writing students' yaw (median) |")
    L.append("|---|---|---|---|---|")
    for fr, r in report.items():
        base = [s["yaw"] for k, s in r["seats"].items() if k not in turned and s["yaw"] is not None]
        med = f"{np.median(base):+.2f}" if base else "-"
        for seat, pose in turned.items():
            if seat in r["seats"]:
                y = r["seats"][seat]["yaw"]
                L.append(f"| {fr} | {seat} | {pose} | {'-' if y is None else f'{y:+.2f}'} | {med} |")
    L.append("\n## Phone detection near students who hold a phone (confidence; - = missed)\n")
    L.append("| frame | seat | distance (m) | " + " | ".join(det_names) + " |")
    L.append("|---" * (3 + len(det_names)) + "|")
    for fr, r in report.items():
        for seat in sorted(phone_seats | calc_seats):
            if seat in r["seats"]:
                s = r["seats"][seat]
                tag = seat + (" (calculator)" if seat in calc_seats else "")
                L.append(f"| {fr} | {tag} | {s['dist']:.1f} | "
                         + " | ".join("-" if s[f'phone_{n}'] is None else f"{s[f'phone_{n}']:.2f}" for n in det_names) + " |")
    fp = {n: sum(1 for r in report.values() for k, s in r["seats"].items()
                 if s[f"phone_{n}"] is not None and k not in phone_seats) for n in det_names}
    L.append(f"\nPhone boxes next to students WITHOUT a phone (false positives): {fp}\n")
    (d / "feasibility.md").write_text("\n".join(L), encoding="utf-8")
    (d / "feasibility.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"-> {d / 'feasibility.md'}")


if __name__ == "__main__":
    main()
