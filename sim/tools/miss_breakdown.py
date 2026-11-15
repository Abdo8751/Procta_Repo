"""Why PROCTA missed cheaters in an experiment run: never detected, detected in less than 30 % of the frames of
its rounds, or detected but not confirmed.

  python sim/tools/miss_breakdown.py [--dir results/sim_exp3]   ->  <dir>/misses.json

One incident = one cheating student (all rounds). Caught = PROCTA alerted on any round. Detected share = frames
with the behaviour detected / frames of the rounds (64 ms per frame), from the run's signals (compose_demo).
"""

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "sim"), str(ROOT / "sim" / "tools")]

import compose_demo as C  # noqa: E402
import hall_layout as H  # noqa: E402

FRAME_S = 0.064


def breakdown(base):
    out = {"caught": 0, "never_detected": 0, "detected_under_30pct": 0, "detected_not_confirmed": 0}
    for run in sorted(base.glob("s*")):
        if not run.name[1:].isdigit() or not (run / "robot_metrics.json").exists():
            continue
        meta = json.loads(next(run.glob("scenario_*.json")).read_text(encoding="utf-8")).get("meta", {})
        H.set_students(meta.get("students"))
        with contextlib.redirect_stdout(io.StringIO()):
            gt, _ = C.load_run(run)
            C.explain(gt, C.read_frames(run / "view.tsv"), C.read_frames(run / "signals.tsv", signals=True),
                      C.trace(run), C.dim_periods(C.scenario_json(run)))
        incidents = {}
        for g in gt:
            if g["target"] and "inc=" in g["note"]:
                incidents.setdefault(g["note"].split()[0], []).append(g)
        for gs in incidents.values():
            if any(g["alert"] or g.get("covered") for g in gs):
                out["caught"] += 1
                continue
            frames = sum(g.get("detected", 0) for g in gs)
            n = sum(max((g["end"] - g["start"]) / FRAME_S, 1) for g in gs)
            key = ("never_detected" if frames == 0 else "detected_under_30pct" if frames / n < 0.3
                   else "detected_not_confirmed")
            out[key] += 1
    H.set_students(None)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_exp3")
    base = ROOT / ap.parse_args().dir
    out = breakdown(base)
    (base / "misses.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
