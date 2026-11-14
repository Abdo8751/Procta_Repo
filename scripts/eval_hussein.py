"""PROCTA on the Hashemite University "student cheating in paper-based exams" dataset (Hussein et al., 2022).

37 clips (5-14 s, 1920x1080, 24 fps), Canon camera about 3 m in front of two students sitting side by side.
File names: v_c<class>_s<a>[_s<b>].MOV (v1 / v2 = two takes). Classes (from the README order and the images):
  c1 using a phone (E1)        c2 exchanging exam papers (E2, the pair)    c3 looking at a neighbour's paper (E3)
  c4 using a cheat sheet (not a PROCTA event)                              c5 not cheating
Subjects 1-8 in pairs (1,2) (3,4) (5,6) (7,8); odd = left student, even = right student. A clip's label holds for
the whole clip (no start / end times), so the label interval is the clip.

Protocol (participants split, thresholds frozen before testing):
  tuning = subjects 1-4, test = subjects 5-8. The only tuned value is the head-turn threshold (head_yaw_thr),
  chosen on the tuning clips and then used once on the test clips.

  python scripts/extract_detections.py --video <clip> --imgsz 640 --det-imgsz 960 --stride 2 \
         --out data/detections/hussein/<clip>.jsonl          (once per clip)
  python scripts/eval_hussein.py

Output: results/eval/hussein/ (labels, alerts, results per dataset split). No images are written.
"""

import csv
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from procta.config import load_config  # noqa: E402
from procta.detect import load_detections  # noqa: E402
from procta.labels import write_labels  # noqa: E402
from procta.temporal import run_policy  # noqa: E402

DET = ROOT / "data/detections/hussein"
OUT = ROOT / "results/eval/hussein"
CLASSES = {1: ("E1", "phone"), 2: ("E2", "exchange"), 3: ("E3", "looking"), 4: (None, "cheat sheet"),
           5: (None, "not cheating")}
MODES = {"frame": "B0 frame-level", "baseline": "B1 3-s persistence", "improved": "B1 + consolidation",
         "improved_exp": "temporal, robot-experiment settings", "context": "PROCTA live (+ repeat rule)"}
TUNE_SUBJECTS, TEST_SUBJECTS = {1, 2, 3, 4}, {5, 6, 7, 8}
YAW_GRID = (0.10, 0.12, 0.15, 0.18, 0.20, 0.25)


def parse(stem):
    m = re.match(r"v_c(\d)_s(\d)(?:_s(\d))?(?:_v\d)?$", stem)
    c, a, b = int(m.group(1)), int(m.group(2)), m.group(3)
    subjects = [a] + ([int(b)] if b else [])
    pair = (a - 1) // 2
    return c, subjects, (2 * pair + 1, 2 * pair + 2)


def side_map(frames, pair):
    """track id -> subject, by the track's median horizontal position (left = odd subject)."""
    xs = {}
    for fr in frames:
        w = fr.get("wh", [1920, 1080])[0]
        big = sorted(fr["persons"], key=lambda p: -(p["box"][2] - p["box"][0]) * (p["box"][3] - p["box"][1]))[:2]
        for p in big:
            xs.setdefault(p["id"], []).append((p["box"][0] + p["box"][2]) / 2 / w)
    return {tid: f"s{pair[0] if st.median(v) < 0.5 else pair[1]}" for tid, v in xs.items() if len(v) >= 3}


def labels_for(c, subjects, duration):
    ev, name = CLASSES[c]
    if ev is None:
        return []
    who = ["+".join(f"s{s}" for s in subjects)] if ev == "E2" else [f"s{s}" for s in subjects]
    return [{"student_id": w, "event": ev, "start_s": 0.0, "end_s": duration, "lookalike_tag": "", "incident": ""}
            for w in who]


def alerts_for(frames, mode, cfg, tracks):
    out = []
    if mode == "improved_exp":                      # the robot experiment's frozen settings (sim/pipeline.py)
        import copy
        cfg = copy.copy(cfg)
        cfg.event_persistence_s = {"material_exchange": 1.0, "phone_in_hand": 1.5}
        cfg.min_alert_confidence = 0.45
        mode = "improved"
    for a in run_policy(frames, mode, cfg, context=None):
        ids = [tracks.get(int(t)) for t in str(a.track_id).split("+") if t.strip().isdigit()]
        if not ids or None in ids:
            continue
        out.append({"track_id": "+".join(sorted(ids)), "event_type": a.event_type, "t_alert": round(a.t_alert, 3),
                    "t_start": round(a.t_start, 3), "confidence": round(a.confidence, 3)})
    return out


def run(yaw_thr, subjects_keep, tag, modes=MODES):
    """-> manifest rows for the clips whose cheating subjects are all in subjects_keep."""
    from procta.labels import read_alerts, read_labels  # noqa: F401  (format check)
    cfg = load_config(None)
    cfg.calibration_frames = 8                       # clips are 5-14 s: calibrate over the first ~1.3 s
    cfg.head_yaw_thr = yaw_thr
    rows = []
    for f in sorted(DET.glob("v_c*.jsonl")):
        c, subjects, pair = parse(f.stem)
        if not set(pair) <= subjects_keep:
            continue
        meta, frames = load_detections(f)
        dur = meta.get("duration_s") or frames[-1]["t"]
        tracks = side_map(frames, pair)
        lab = write_labels(OUT / tag / "labels" / f"{f.stem}.csv", labels_for(c, subjects, dur))
        for mode, name in modes.items():
            p = OUT / tag / "alerts" / mode / f"{f.stem}.csv"
            p.parent.mkdir(parents=True, exist_ok=True)
            al = alerts_for(frames, mode, cfg, tracks)
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, ["track_id", "event_type", "t_alert", "t_start", "confidence"])
                w.writeheader()
                w.writerows(al)
            rows.append({"dataset": f"hussein_{tag}", "session": f.stem, "config": name, "labels": str(lab),
                         "alerts": str(p), "duration_s": dur, "class": c})
    return rows


def main():
    import evaluate as EV
    from procta import event_eval as E
    # 1. tune the head-turn threshold on subjects 1-4 (B1 + consolidation, E3 F1 minus false alerts)
    best, best_score = None, -1e9
    tuning = []
    for thr in YAW_GRID:
        rows = run(thr, TUNE_SUBJECTS, "tune", {"improved": MODES["improved"]})
        s = EV.evaluate_manifest(rows, OUT / "tune_tmp", n_boot=0)[f"hussein_tune"][MODES["improved"]]
        from procta.labels import read_alerts, read_labels
        sc = [E.score_session(read_labels(r["labels"]), read_alerts(r["alerts"])) for r in rows]
        e3 = E.summarize([{"scores": x, "duration_s": float(r["duration_s"])} for x, r in zip(sc, rows)])["E3"]
        f1 = 0 if not (e3["precision"] == e3["precision"] and e3["recall"] == e3["recall"]) or \
            e3["precision"] + e3["recall"] == 0 else 2 * e3["precision"] * e3["recall"] / (e3["precision"] + e3["recall"])
        tuning.append((thr, e3["recall"], e3["false"], f1, s["false_per_hour"]))
        if f1 > best_score:
            best, best_score = thr, f1
    print("tuning (yaw thr, E3 recall, E3 false alerts, E3 F1, all false/h):")
    for t in tuning:
        print("  ", t)
    print(f"frozen head_yaw_thr = {best}")
    # 2. test once on subjects 5-8 with the frozen value; also report the untuned default (0.25) on all clips
    rows = run(best, TEST_SUBJECTS, "test") + run(0.25, TEST_SUBJECTS | TUNE_SUBJECTS, "all_default")
    summary = EV.evaluate_manifest(rows, OUT, n_boot=0)
    (OUT / "tuning.md").write_text(
        "| head_yaw_thr | E3 recall | E3 false alerts | E3 F1 | false alerts / h (all) |\n|---|---|---|---|---|\n"
        + "\n".join(f"| {t} | {r:.2f} | {fa} | {f:.2f} | {fh:.0f} |" for t, r, fa, f, fh in tuning)
        + f"\n\nFrozen: {best} (best E3 F1 on subjects 1-4).\n", encoding="utf-8")
    # per-class clip view: did any alert of the right kind fire on the right student?
    lines = ["| split | class | clips | " + " | ".join(MODES.values()) + " |", "|---|---|---|" + "---|" * len(MODES)]
    from procta.labels import read_alerts, read_labels
    for tag in ("test", "all_default"):
        rs = [r for r in rows if r["dataset"] == f"hussein_{tag}"]
        for c in range(1, 6):
            cells = []
            n = len({r["session"] for r in rs if r["class"] == c})
            for name in MODES.values():
                hit = 0
                for r in rs:
                    if r["class"] != c or r["config"] != name:
                        continue
                    al = read_alerts(r["alerts"])
                    lab = read_labels(r["labels"])
                    if lab:
                        hit += any(a["event"] == l["event"] and a["student_id"] == l["student_id"] for a in al for l in lab)
                    else:
                        hit += len(al)
                cells.append(str(hit))
            lines.append(f"| {tag} | c{c} {CLASSES[c][1]} | {n} | " + " | ".join(cells) + " |")
    (OUT / "per_class.md").write_text(
        "Cheating classes: clips where the right event fired on the right student. "
        "c4 / c5: number of E1-E3 alerts (all false).\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print((OUT / "per_class.md").read_text(encoding="utf-8"))
    for ds, cfgs in summary.items():
        print(ds)
        for c, m in cfgs.items():
            print(f"  {c:40s} P {E.fmt(m['precision'])} R {E.fmt(m['recall'])} FA/h {E.fmt(m['false_per_hour'], 0)}"
                  f" dup {E.fmt(m['duplicates_per_match'])} delay {E.fmt(m['delay_median_s'], 1)}")


if __name__ == "__main__":
    main()
